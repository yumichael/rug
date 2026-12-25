// Offline coefficient certificate builder. All keys are compared in full.
#include <algorithm>
#include <cstdint>
#include <vector>

using std::vector;

static vector<int> first_orders(const vector<long long>& feature, const int* orders, int count) {
    const int width = static_cast<int>(feature.size());
    vector<int> ties{0};
    for (int p = 1; p < count; ++p) {
        const int* a = orders + p * width;
        const int* b = orders + ties.front() * width;
        int i = 0;
        while (i < width && feature[a[i]] == feature[b[i]]) ++i;
        if (i == width) ties.push_back(p);
        else if (feature[a[i]] < feature[b[i]]) ties.assign(1, p);
    }
    return ties;
}

static bool visible(const int* raw, int rows, int cols, const int* shift, bool horizontal) {
    for (int y = 0; y < rows; ++y)
        for (int x = 0; x < cols; ++x)
            if (raw[y * cols + x] != raw[horizontal ? y * cols + shift[x] : shift[y] * cols + x]) return true;
    return false;
}

extern "C" void orbit_keys(const int* tables, int count, int rows, int cols, int alphabet,
                           const int* yp, int ny, const int* xp, int nx, const int* dy, const int* dx,
                           int shared, uint16_t* output, int* metadata) {
    const int cells = rows * cols;
    const int key_size = shared ? rows * (rows + 1) / 2 : cells;
    vector<int> frequency(alphabet), label(alphabet);
    vector<int64_t> seen(alphabet, -1);
    vector<uint16_t> candidate(key_size);
    int64_t generation = 0;
    for (int i = 0; i < count; ++i) {
        const int* raw = tables + i * cells;
        int* result = metadata + 2 * i;
        result[0] = result[1] = 0;
        if (!shared && (!visible(raw, rows, cols, dy, false) || !visible(raw, rows, cols, dx, true))) continue;
        for (int p = 0; p < cells; ++p) ++frequency[raw[p]];
        vector<long long> ry(rows, 0), cx(cols, 0);
        for (int y = 0; y < rows; ++y) {
            for (int x = 0; x < cols; ++x) {
                long long multiplicity = frequency[raw[y * cols + x]];
                ry[y] += multiplicity * multiplicity;
                cx[x] += multiplicity * multiplicity;
            }
            if (shared) ry[y] = ry[y] * (cells + 1) + frequency[raw[y * cols + y]];
        }
        for (int p = 0; p < cells; ++p) frequency[raw[p]] = 0;
        const auto yorders = first_orders(ry, yp, ny);
        const auto xorders = shared ? vector<int>{0} : first_orders(cx, xp, nx);
        uint16_t* best = output + i * key_size;
        int ties = 0;
        for (int py : yorders) for (int px : xorders) {
            ++generation;
            const int* yorder = yp + py * rows;
            const int* xorder = shared ? yorder : xp + px * cols;
            int groups = 0, index = 0, relation = ties ? 0 : -1;
            for (int y = 0; y < rows && relation <= 0; ++y) {
                for (int x = shared ? y : 0; x < cols; ++x) {
                    int value = raw[yorder[y] * cols + xorder[x]];
                    if (seen[value] != generation) {
                        seen[value] = generation;
                        label[value] = groups++;
                    }
                    int next = label[value];
                    candidate[index] = static_cast<uint16_t>(next);
                    if (!relation) relation = next - best[index];
                    ++index;
                    if (relation > 0) break;
                }
            }
            if (relation < 0) {
                std::copy(candidate.begin(), candidate.end(), best);
                result[0] = groups;
                ties = 1;
            } else if (!relation) ++ties;
        }
        result[1] = ny * (shared ? 1 : nx) / ties;
    }
}
