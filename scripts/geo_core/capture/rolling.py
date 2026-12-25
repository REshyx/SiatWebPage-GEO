"""Refill only after every platform in a question has settled."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED


def run(initial, take, work, workers=9):
    """Each group is a sequence of work items. take() claims at most one group."""
    pending = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        def dispatch(group):
            token = object()
            for item in group:
                pending[pool.submit(work, item)] = token

        for group in initial:
            dispatch(group)
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            touched = set()
            for future in done:
                future.result()
                touched.add(pending.pop(future))
            for _ in touched.difference(pending.values()):
                group = take()
                if group:
                    dispatch(group)
