/* ============================================================================
 * PipeGuard-RV Real C Benchmark 3: Binary Search
 * Exercises data-dependent branching, signed comparisons, and array indexing.
 * ============================================================================ */
#include <stdint.h>

static const int32_t sorted[16] = {
    -50, -22, -9, 0, 3, 7, 12, 18, 25, 31, 44, 59, 73, 88, 95, 120
};

static const int32_t queries[6] = {
    -50, 18, 120, 44, 15, 999
};

static int32_t bsearch_rv32i(int32_t key) {
    int32_t lo = 0;
    int32_t hi = 15;

    while (lo <= hi) {
        int32_t mid = (lo + hi) >> 1;
        int32_t val = sorted[mid];
        if (val == key) {
            return mid;
        } else if (val < key) {
            lo = mid + 1;
        } else {
            hi = mid - 1;
        }
    }
    return -1;
}

int main(void) {
    int32_t acc = 0;
    for (int32_t i = 0; i < 6; i++) {
        int32_t idx = bsearch_rv32i(queries[i]);
        acc = (acc << 4) ^ (idx & 0xFF);
    }
    return (int)acc;
}
