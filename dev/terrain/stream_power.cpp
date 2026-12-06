// Fluvial (stream power) erosion over a float heightfield, for the terrain sample's generator: the branching valleys
// and sharp ridges of real ranges, which droplets that live a few dozen cells never cut.
//
//   stream_power <in.f32> <size> <spacing_m> <iterations> <k> <m> <talus> <out.f32> <out_area.f32> [<uplift.f32> <rate>]
//
// With an uplift map the landscape grows instead: the input heights are its start, and each iteration first raises
// every cell by its uplift times the rate (metres), so rivers cut the ranges as they rise and the valleys branch.
// Each iteration routes each cell to its steepest lower neighbour over the heights with their pits filled (priority
// flood, so every cell drains to the edge), gathers the drainage area down the routes, then lowers every cell toward its receiver at the
// stream power law's rate k * area^m * slope, solved implicitly downstream first so large steps stay stable. Slopes
// steeper than the talus slope (rise over run) then settle. The edge cells are the base level and keep their height.
// The area map is the last iteration's drainage area in square metres: where rivers run.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <queue>
#include <random>
#include <vector>

namespace
{
const int OX[8] = {1, -1, 0, 0, 1, 1, -1, -1};
const int OY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
const float DIST[8] = {1.0f, 1.0f, 1.0f, 1.0f, 1.41421356f, 1.41421356f, 1.41421356f, 1.41421356f};
/// The least rise a filled pit gets over the cell it drains through, so the routes through it stay strict.
const float FILL_EPSILON = 1e-3f;
/// The routing noise's reach, as a share of a cell's width in height.
const float ROUTE_JITTER = 0.15f;

auto read_floats(const char* path, size_t count) -> std::vector<float>
{
    std::vector<float> values(count);
    FILE* f = std::fopen(path, "rb");
    if(f == nullptr || std::fread(values.data(), sizeof(float), count, f) != count)
    {
        std::fprintf(stderr, "cannot read %s\n", path);
        std::exit(1);
    }
    std::fclose(f);
    return values;
}

void write_floats(const char* path, const std::vector<float>& values)
{
    FILE* f = std::fopen(path, "wb");
    if(f == nullptr || std::fwrite(values.data(), sizeof(float), values.size(), f) != values.size())
    {
        std::fprintf(stderr, "cannot write %s\n", path);
        std::exit(1);
    }
    std::fclose(f);
}

/// Raises every pit to the level it spills at (plus a hair a cell), so every cell drains to the edge.
void fill_pits(std::vector<float>& h, int n)
{
    using entry = std::pair<float, int>;
    std::priority_queue<entry, std::vector<entry>, std::greater<entry>> open;
    std::vector<uint8_t> closed(h.size(), 0);
    for(int y = 0; y < n; ++y)
    {
        for(int x = 0; x < n; ++x)
        {
            if(x == 0 || y == 0 || x == n - 1 || y == n - 1)
            {
                const int i = y * n + x;
                open.push({h[i], i});
                closed[i] = 1;
            }
        }
    }
    while(!open.empty())
    {
        const auto [level, i] = open.top();
        open.pop();
        const int x = i % n;
        const int y = i / n;
        for(int k = 0; k < 8; ++k)
        {
            const int nx = x + OX[k];
            const int ny = y + OY[k];
            if(nx < 0 || ny < 0 || nx >= n || ny >= n)
            {
                continue;
            }
            const int j = ny * n + nx;
            if(closed[j])
            {
                continue;
            }
            closed[j] = 1;
            h[j] = std::max(h[j], level + FILL_EPSILON);
            open.push({h[j], j});
        }
    }
}

void iterate(std::vector<float>& h, std::vector<float>& area, int n, float spacing, float k, float m, float talus,
             const std::vector<float>& uplift, float rate)
{
    if(!uplift.empty())
    {
        for(int y = 1; y < n - 1; ++y)
        {
            for(int x = 1; x < n - 1; ++x)
            {
                h[size_t(y) * n + x] += uplift[size_t(y) * n + x] * rate;
            }
        }
    }
    // Routes run over the heights with their pits filled; the erosion lowers the heights themselves, so a basin stays
    // a basin (a lake's bed) rather than rising to its rim.
    std::vector<float> filled = h;
    fill_pits(filled, n);
    // A little noise on the routes' heights, new each iteration, so a choice among nearly equal slopes does not always
    // fall on the same grid direction: rivers meander instead of running down the grid's lines.
    static std::mt19937 jitter_rng(17u);
    std::uniform_real_distribution<float> jitter(0.0f, ROUTE_JITTER * spacing);
    std::vector<float> routed = filled;
    for(auto& value : routed)
    {
        value += jitter(jitter_rng);
    }
    const size_t count = h.size();
    std::vector<int> receiver(count);
    std::vector<float> run(count, 1.0f);
    for(int y = 0; y < n; ++y)
    {
        for(int x = 0; x < n; ++x)
        {
            const int i = y * n + x;
            receiver[i] = i;
            if(x == 0 || y == 0 || x == n - 1 || y == n - 1)
            {
                continue;
            }
            float steepest = 0.0f;
            for(int d = 0; d < 8; ++d)
            {
                const int j = (y + OY[d]) * n + (x + OX[d]);
                const float slope = (routed[i] - routed[j]) / DIST[d];
                if(slope > steepest)
                {
                    steepest = slope;
                    receiver[i] = j;
                    run[i] = DIST[d] * spacing;
                }
            }
        }
    }
    // Every cell after the cell it drains into: sorted by height (the filled field drains strictly downhill).
    std::vector<int> order(count);
    for(size_t i = 0; i < count; ++i)
    {
        order[i] = int(i);
    }
    std::sort(order.begin(), order.end(), [&](int a, int b) { return filled[a] < filled[b]; });
    const float cell_area = spacing * spacing;
    std::fill(area.begin(), area.end(), cell_area);
    for(size_t o = count; o-- > 0;)
    {
        const int i = order[o];
        if(receiver[i] != i)
        {
            area[receiver[i]] += area[i];
        }
    }
    // Downstream first: each cell solves against its receiver's new height.
    for(size_t o = 0; o < count; ++o)
    {
        const int i = order[o];
        const int r = receiver[i];
        if(r == i)
        {
            continue;
        }
        const float f = k * std::pow(area[i], m) / run[i];
        const float lowered = (h[i] + f * h[r]) / (1.0f + f);
        h[i] = std::min(h[i], std::max(lowered, h[r]));
    }
    // Hillslopes steeper than the talus slope settle toward their lower neighbours.
    std::vector<float> change(count, 0.0f);
    const float talus_rise = talus * spacing;
    for(int y = 1; y < n - 1; ++y)
    {
        for(int x = 1; x < n - 1; ++x)
        {
            const int i = y * n + x;
            for(int d = 0; d < 4; ++d)
            {
                const int j = (y + OY[d]) * n + (x + OX[d]);
                const float excess = h[i] - h[j] - talus_rise;
                if(excess > 0.0f)
                {
                    change[i] -= excess * 0.12f;
                    change[j] += excess * 0.12f;
                }
            }
        }
    }
    for(size_t i = 0; i < count; ++i)
    {
        h[i] += change[i];
    }
}
} // namespace

int main(int argc, char** argv)
{
    if(argc < 10)
    {
        std::fprintf(stderr, "stream_power <in.f32> <size> <spacing_m> <iterations> <k> <m> <talus> <out.f32> <out_area.f32>\n");
        return 1;
    }
    const int n = std::atoi(argv[2]);
    const float spacing = float(std::atof(argv[3]));
    const int iterations = std::atoi(argv[4]);
    const float k = float(std::atof(argv[5]));
    const float m = float(std::atof(argv[6]));
    const float talus = float(std::atof(argv[7]));
    auto h = read_floats(argv[1], size_t(n) * n);
    std::vector<float> uplift;
    float rate = 0.0f;
    if(argc >= 12)
    {
        uplift = read_floats(argv[10], size_t(n) * n);
        rate = float(std::atof(argv[11]));
    }
    std::vector<float> area(h.size(), spacing * spacing);
    for(int it = 0; it < iterations; ++it)
    {
        iterate(h, area, n, spacing, k, m, talus, uplift, rate);
    }
    write_floats(argv[8], h);
    write_floats(argv[9], area);
    return 0;
}
