"""Export selected test IDs from native collection, in bounded batches."""

from itertools import islice

BATCH_SIZE = 256


# Do not collect again or parse terminal output; the selection is already final.
def batches(nodeids, deselected=None):
    count = len(nodeids)
    iterator = iter(nodeids)
    for offset in range(0, max(1, count), BATCH_SIZE):
        result = {
            "selected_count": count,
            "offset": offset,
            "nodeids": list(islice(iterator, BATCH_SIZE)),
        }
        if deselected is not None:
            result["deselected_count"] = deselected
        yield result
