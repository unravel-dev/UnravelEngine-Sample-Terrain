// Hydraulic (water droplet) and thermal erosion over a float heightfield, for the terrain sample's generator.
//
//   erode <in.f32> <size> <droplets> <seed> <out_heights.f32> <out_flow.f32> <out_deposit.f32>
//
// The heightfield is size x size floats in metres, row by row. Droplets run downhill picking up sediment where they
// speed up and dropping it where they slow down, which carves gullies and lays fans at their feet; thermal passes
// then let slopes steeper than the talus angle settle. The flow map counts droplet visits per cell (where water
// runs), the deposit map the sediment laid down (screes, fans, valley floors).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

namespace
{
struct params
{
    float inertia = 0.05f;
    float capacity = 4.0f;
    float min_capacity = 0.01f;
    float deposition = 0.3f;
    float erosion = 0.3f;
    float evaporation = 0.012f;
    float gravity = 4.0f;
    int radius = 3;
    int lifetime = 64;
    float start_speed = 1.0f;
    float start_water = 1.0f;
};

struct gradient
{
    float height;
    float gx;
    float gy;
};

auto sample(const std::vector<float>& h, int n, float x, float y) -> gradient
{
    const int cx = int(x);
    const int cy = int(y);
    const float u = x - float(cx);
    const float v = y - float(cy);
    const size_t i = size_t(cy) * n + cx;
    const float nw = h[i];
    const float ne = h[i + 1];
    const float sw = h[i + n];
    const float se = h[i + n + 1];
    gradient g;
    g.gx = (ne - nw) * (1 - v) + (se - sw) * v;
    g.gy = (sw - nw) * (1 - u) + (se - ne) * u;
    g.height = nw * (1 - u) * (1 - v) + ne * u * (1 - v) + sw * (1 - u) * v + se * u * v;
    return g;
}

/// The cells within the brush radius of each cell and their weights, so erosion spreads over a disc.
struct brush
{
    std::vector<std::vector<int>> offsets_x;
    std::vector<std::vector<int>> offsets_y;
    std::vector<std::vector<float>> weights;
};

auto make_brush(int radius) -> brush
{
    brush b;
    std::vector<int> ox;
    std::vector<int> oy;
    std::vector<float> w;
    float sum = 0.0f;
    for(int y = -radius; y <= radius; ++y)
    {
        for(int x = -radius; x <= radius; ++x)
        {
            const float d = std::sqrt(float(x * x + y * y));
            if(d < float(radius))
            {
                ox.push_back(x);
                oy.push_back(y);
                w.push_back(1.0f - d / float(radius));
                sum += w.back();
            }
        }
    }
    for(auto& value : w)
    {
        value /= sum;
    }
    b.offsets_x.push_back(ox);
    b.offsets_y.push_back(oy);
    b.weights.push_back(w);
    return b;
}

void hydraulic(std::vector<float>& h, std::vector<float>& flow, std::vector<float>& deposit, int n, long droplets, unsigned seed)
{
    const params p;
    const brush b = make_brush(p.radius);
    std::mt19937 rng(seed);
    std::uniform_real_distribution<float> place(float(p.radius), float(n - 1 - p.radius) - 0.001f);
    for(long d = 0; d < droplets; ++d)
    {
        float x = place(rng);
        float y = place(rng);
        float dx = 0.0f;
        float dy = 0.0f;
        float speed = p.start_speed;
        float water = p.start_water;
        float sediment = 0.0f;
        for(int life = 0; life < p.lifetime; ++life)
        {
            const int cx = int(x);
            const int cy = int(y);
            const float u = x - float(cx);
            const float v = y - float(cy);
            const gradient g = sample(h, n, x, y);
            dx = dx * p.inertia - g.gx * (1 - p.inertia);
            dy = dy * p.inertia - g.gy * (1 - p.inertia);
            const float len = std::sqrt(dx * dx + dy * dy);
            if(len > 0.0f)
            {
                dx /= len;
                dy /= len;
            }
            x += dx;
            y += dy;
            if((dx == 0.0f && dy == 0.0f) || x < float(p.radius) || y < float(p.radius) || x >= float(n - 1 - p.radius) ||
               y >= float(n - 1 - p.radius))
            {
                break;
            }
            flow[size_t(cy) * n + cx] += water;
            const float new_height = sample(h, n, x, y).height;
            const float delta = new_height - g.height;
            const float capacity = std::max(-delta * speed * water * p.capacity, p.min_capacity);
            const size_t i = size_t(cy) * n + cx;
            if(sediment > capacity || delta > 0.0f)
            {
                // Uphill or full: drop sediment around the old cell, at most what fills the dip behind it.
                const float amount = delta > 0.0f ? std::min(delta, sediment) : (sediment - capacity) * p.deposition;
                sediment -= amount;
                h[i] += amount * (1 - u) * (1 - v);
                h[i + 1] += amount * u * (1 - v);
                h[i + n] += amount * (1 - u) * v;
                h[i + n + 1] += amount * u * v;
                deposit[i] += amount;
            }
            else
            {
                // Pick up sediment over the brush, never more than the drop in height.
                const float amount = std::min((capacity - sediment) * p.erosion, -delta);
                const auto& ox = b.offsets_x[0];
                const auto& oy = b.offsets_y[0];
                const auto& w = b.weights[0];
                for(size_t k = 0; k < w.size(); ++k)
                {
                    const size_t j = size_t(cy + oy[k]) * n + size_t(cx + ox[k]);
                    const float take = std::min(h[j], amount * w[k]);
                    h[j] -= take;
                    sediment += take;
                }
            }
            speed = std::sqrt(std::max(speed * speed + delta * p.gravity, 0.0f));
            water *= 1 - p.evaporation;
        }
    }
}

void thermal(std::vector<float>& h, std::vector<float>& deposit, int n, float talus, int passes, float rate)
{
    std::vector<float> change(h.size());
    const int ox[8] = {1, -1, 0, 0, 1, 1, -1, -1};
    const int oy[8] = {0, 0, 1, -1, 1, -1, 1, -1};
    const float dist[8] = {1, 1, 1, 1, 1.41421f, 1.41421f, 1.41421f, 1.41421f};
    for(int pass = 0; pass < passes; ++pass)
    {
        std::fill(change.begin(), change.end(), 0.0f);
        for(int y = 1; y < n - 1; ++y)
        {
            for(int x = 1; x < n - 1; ++x)
            {
                const size_t i = size_t(y) * n + x;
                float total = 0.0f;
                float excess[8];
                for(int k = 0; k < 8; ++k)
                {
                    const float diff = h[i] - h[size_t(y + oy[k]) * n + size_t(x + ox[k])] - talus * dist[k];
                    excess[k] = diff > 0.0f ? diff : 0.0f;
                    total += excess[k];
                }
                if(total <= 0.0f)
                {
                    continue;
                }
                float most = 0.0f;
                for(float e : excess)
                {
                    most = std::max(most, e);
                }
                const float moved = most * 0.5f * rate;
                change[i] -= moved;
                for(int k = 0; k < 8; ++k)
                {
                    if(excess[k] > 0.0f)
                    {
                        const size_t j = size_t(y + oy[k]) * n + size_t(x + ox[k]);
                        change[j] += moved * excess[k] / total;
                        deposit[j] += moved * excess[k] / total;
                    }
                }
            }
        }
        for(size_t i = 0; i < h.size(); ++i)
        {
            h[i] += change[i];
        }
    }
}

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
    if(f == nullptr)
    {
        std::fprintf(stderr, "cannot write %s\n", path);
        std::exit(1);
    }
    std::fwrite(values.data(), sizeof(float), values.size(), f);
    std::fclose(f);
}
} // namespace

int main(int argc, char** argv)
{
    if(argc < 8)
    {
        std::fprintf(stderr, "usage: erode in.f32 size droplets seed out_heights.f32 out_flow.f32 out_deposit.f32\n");
        return 1;
    }
    const int n = std::atoi(argv[2]);
    const long droplets = std::atol(argv[3]);
    const unsigned seed = unsigned(std::atoi(argv[4]));
    auto h = read_floats(argv[1], size_t(n) * n);
    std::vector<float> flow(h.size(), 0.0f);
    std::vector<float> deposit(h.size(), 0.0f);
    // Water first, in rounds with a little settling between, then the slopes settle at a scree's angle.
    const int rounds = 4;
    for(int round = 0; round < rounds; ++round)
    {
        hydraulic(h, flow, deposit, n, droplets / rounds, seed + unsigned(round));
        thermal(h, deposit, n, 0.9f, 2, 0.5f);
        std::printf("round %d done\n", round + 1);
        std::fflush(stdout);
    }
    thermal(h, deposit, n, 0.75f, 6, 0.4f);
    write_floats(argv[5], h);
    write_floats(argv[6], flow);
    write_floats(argv[7], deposit);
    return 0;
}
