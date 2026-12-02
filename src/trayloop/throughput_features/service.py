from dataclasses import dataclass, replace
from math import isfinite

from .contracts import Decision, TrayRequest
from .features_rules import evaluate, reinforce, verification_budget, washing_shift, verify_need, shift_disposition
from ..primitives import Problem


@dataclass(frozen=True)
class ServiceResult:
    edition: int
    signal_head: int
    allowed: tuple[Decision, ...]
    withheld: tuple[Decision, ...]
    deferred: tuple
    review: dict


def decide(retrieval, live, frame, intent):
    if retrieval.edition != live.edition or intent.stamp != retrieval.stamp:
        raise Problem('POLICY_VERSION_CHANGED', status=409)
    requirements = TrayRequest.read(intent.facts)
    verify_need(requirements)
    budget = verification_budget(frame.size)
    evaluated = evaluate(retrieval.hits[:budget], requirements, frame, live.states)
    deferred = tuple(retrieval.hits[budget:])
    admitted = [entry for entry in evaluated if entry.eligible]
    withheld = [entry for entry in evaluated if not entry.eligible]
    shortfall = frame.size - len(admitted)
    if retrieval.hits and shortfall > 0:
        extra, refused = reinforce(retrieval.standby, shortfall, budget-len(evaluated),
                                   requirements, frame, live.states)
        admitted.extend(extra)
        withheld.extend(refused)
    matched = {hit.row['key'] for hit in retrieval.hits}
    verified = [entry.hit.row['key'] for entry in evaluated]
    if len(set(verified)) != len(verified) or set(verified) != matched-{hit.row['key'] for hit in deferred}:
        raise RuntimeError('business decisions must account for each candidate exactly once')
    for entry in (*admitted, *withheld):
        if entry.hit.edition != retrieval.edition or not isfinite(entry.value):
            raise RuntimeError('decision issued with inconsistent search evidence')
    allowed = tuple(replace(entry,details={**entry.details,**washing_shift(entry.hit,requirements,frame)})
                    for entry in admitted)
    rejected = tuple(withheld)
    report = shift_disposition(requirements,allowed,rejected)
    ledger = report['warehouse_release']
    ledger['verification_budget'] = budget
    ledger['standby_admitted'] = sum(1 for entry in allowed if 'standby' in entry.hit.routes)
    return ServiceResult(retrieval.edition, live.sequence, allowed, rejected, deferred, report)
