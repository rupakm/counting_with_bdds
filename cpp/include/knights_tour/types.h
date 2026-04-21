#pragma once

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <functional>
#include <list>
#include <unordered_map>
#include <utility>
#include <vector>

namespace knights_tour {

// --- Vertex type (0-255 suffices up to 16x16 boards) ---
using Vertex = uint8_t;

// --- Edge: pair of vertices, always lo < hi ---
using Edge = std::pair<Vertex, Vertex>;

// --- Profile: packed 2 bits per boundary vertex (0/1/2) into uint64_t ---
//     Supports up to 32 boundary vertices.
using Profile = uint64_t;

inline Profile pack_profile(const uint8_t* degrees, int n) {
    uint64_t p = 0;
    for (int i = 0; i < n; i++) {
        p |= (uint64_t(degrees[i]) & 3) << (2 * i);
    }
    return p;
}

inline void unpack_profile(Profile p, uint8_t* degrees, int n) {
    for (int i = 0; i < n; i++) {
        degrees[i] = (p >> (2 * i)) & 3;
    }
}

inline int profile_degree(Profile p, int i) {
    return (p >> (2 * i)) & 3;
}

inline int profile_sum(Profile p, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s += (p >> (2 * i)) & 3;
    return s;
}

// --- Matching: fixed-size array of edges, no heap allocation ---
struct Matching {
    static constexpr int CAPACITY = 16;
    Edge data[CAPACITY];
    uint8_t count = 0;

    Matching() = default;

    void clear() { count = 0; }
    void push(uint8_t u, uint8_t v) {
        data[count++] = {std::min(u, v), std::max(u, v)};
    }
    void push_edge(Edge e) { data[count++] = e; }
    void pop() { --count; }
    int size() const { return count; }
    bool empty() const { return count == 0; }
    Edge operator[](int i) const { return data[i]; }
    Edge* begin() { return data; }
    Edge* end() { return data + count; }
    const Edge* begin() const { return data; }
    const Edge* end() const { return data + count; }

    void sort() { std::sort(data, data + count); }

    bool operator==(const Matching& o) const {
        return count == o.count &&
               std::memcmp(data, o.data, count * sizeof(Edge)) == 0;
    }
    bool operator!=(const Matching& o) const { return !(*this == o); }
};

struct MatchingHash {
    std::size_t operator()(const Matching& m) const noexcept {
        std::size_t h = 14695981039346656037ULL;
        const auto* bytes = reinterpret_cast<const uint8_t*>(m.data);
        int nbytes = m.count * sizeof(Edge);
        for (int i = 0; i < nbytes; i++) {
            h ^= bytes[i];
            h *= 1099511628211ULL;
        }
        return h;
    }
};

// --- Bucket entry: a matching (non-trivial endpoint pairs) + count ---
struct BucketEntry {
    Matching matching;
    int64_t count;
};

// --- Bucket: packed profile -> list of (matching, count) ---
using Bucket = std::unordered_map<Profile, std::vector<BucketEntry>>;

// --- Board split data ---
struct BoardSplit {
    int rows, cols;
    std::vector<Vertex> L_vertices, U_vertices;
    std::vector<Edge> L_edges, U_edges, crossing;
    std::vector<Vertex> interior_L, boundary_L;
    std::vector<Vertex> interior_U, boundary_U;
};

// --- Normalized crossing edge with precomputed index lookups ---
struct NormalizedCrossing {
    Vertex l_vertex;
    Vertex u_vertex;
    uint8_t l_idx;
    uint8_t u_idx;
};

// --- LRU cache (per-thread) ---
template <typename Key, typename Value, typename Hash = std::hash<Key>>
class LRUCache {
public:
    explicit LRUCache(std::size_t capacity) : capacity_(capacity) {}

    Value* get(const Key& key) {
        auto it = map_.find(key);
        if (it == map_.end()) return nullptr;
        order_.splice(order_.end(), order_, it->second.second);
        return &it->second.first;
    }

    template <typename V>
    void put(const Key& key, V&& value) {
        auto it = map_.find(key);
        if (it != map_.end()) {
            it->second.first = std::forward<V>(value);
            order_.splice(order_.end(), order_, it->second.second);
            return;
        }
        order_.push_back(key);
        auto list_it = std::prev(order_.end());
        map_.emplace(key,
                     std::make_pair(std::forward<V>(value), list_it));
        while (map_.size() > capacity_) {
            map_.erase(order_.front());
            order_.pop_front();
        }
    }

    std::size_t size() const { return map_.size(); }

private:
    std::size_t capacity_;
    std::list<Key> order_;
    std::unordered_map<
        Key,
        std::pair<Value, typename std::list<Key>::iterator>,
        Hash>
        map_;
};

} // namespace knights_tour
