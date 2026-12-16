"""Validate and partition one frozen, homogeneous collection manifest. No I/O."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Batch:
    query_ids: tuple[str, ...]
    models: tuple[str, ...]

    @property
    def calls(self):
        return len(self.query_ids) * len(self.models)


def _ids(items, name):
    if not isinstance(items, (tuple, list)) or not items:
        raise ValueError('Empty or invalid ' + name)
    if any(not isinstance(x, str) or not x.strip() or x.strip() != x for x in items):
        raise ValueError('Malformed ' + name)
    if len(set(items)) != len(items):
        raise ValueError('Duplicate ' + name)
    return tuple(items)


def plan_batches(query_ids, models, *, known_queries, allowed_models,
                 max_runs: int, remaining_calls: int, max_questions: int = 60) -> tuple[Batch, ...]:
    """Plan a single already-deduplicated wave. No partial authorisation or fallback to all.

    Caller groups by project, scope, mode, prompt version, window and repetition first.
    Preserves manifest order. This does not reserve money or dispatch anything.
    """
    ids, targets = _ids(query_ids, 'queries'), _ids(models, 'models')
    if not set(ids).issubset(_ids(known_queries, 'query catalogue')):
        raise ValueError('Unknown query')
    if not set(targets).issubset(_ids(allowed_models, 'model catalogue')):
        raise ValueError('Unauthorised model')
    if any(type(x) is not int or x < 0 for x in (max_runs, max_questions, remaining_calls)):
        raise ValueError('Invalid limit')
    size = min(max_runs // len(targets), max_questions)
    if size < 1:
        raise ValueError('Cannot fit one complete question')
    if len(ids) * len(targets) > remaining_calls:
        raise ValueError('Insufficient authorised calls for this wave')
    return tuple(Batch(ids[i:i + size], targets) for i in range(0, len(ids), size))
