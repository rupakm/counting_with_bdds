#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "knights_tour/alpha.h"
#include "knights_tour/bucket_io.h"
#include "knights_tour/compose.h"
#include "knights_tour/compose_kernel.h"
#include "knights_tour/crossing_enum.h"
#include "knights_tour/cycle_check.h"
#include "knights_tour/knight_graph.h"
#include "knights_tour/types.h"

#include <algorithm>
#include <cstring>

namespace py = pybind11;
using namespace knights_tour;

// Helper: convert Python list of (u, v) tuples to Matching.
static Matching py_to_matching(const py::list& edges) {
    Matching m;
    for (auto item : edges) {
        auto tup = item.cast<py::tuple>();
        uint8_t u = tup[0].cast<uint8_t>();
        uint8_t v = tup[1].cast<uint8_t>();
        m.push(u, v);
    }
    m.sort();
    return m;
}

// Helper: convert Python profile tuple to packed Profile.
static Profile py_to_profile(const py::tuple& t, int n) {
    uint8_t deg[32];
    for (int i = 0; i < n; i++) {
        deg[i] = t[i].cast<uint8_t>();
    }
    return pack_profile(deg, n);
}

PYBIND11_MODULE(knights_tour_cxx, m) {
    m.doc() = "C++ knight's tour composition kernel";

    // --- knight_graph ---
    m.def("knight_edges", [](int rows, int cols) {
        auto edges = knight_edges(rows, cols);
        py::list result;
        for (auto [u, v] : edges)
            result.append(py::make_tuple(static_cast<int>(u),
                                         static_cast<int>(v)));
        return result;
    }, "Generate knight-move edges");

    m.def("split_board", [](int rows, int cols) {
        auto bs = split_board(rows, cols);
        py::dict d;
        py::list bl, bu;
        for (auto v : bs.boundary_L) bl.append(static_cast<int>(v));
        for (auto v : bs.boundary_U) bu.append(static_cast<int>(v));
        d["boundary_L"] = bl;
        d["boundary_U"] = bu;

        py::list cr;
        for (auto [u, v] : bs.crossing)
            cr.append(py::make_tuple(static_cast<int>(u),
                                     static_cast<int>(v)));
        d["crossing"] = cr;
        d["rows"] = bs.rows;
        d["cols"] = bs.cols;
        return d;
    }, "Split board into lower/upper halves");

    // --- cycle_check ---
    m.def("single_cycle_fast", [](int n, py::list pi, py::list beta) {
        return single_cycle_fast(n, py_to_matching(pi), py_to_matching(beta));
    }, "Check if pi + beta forms single n-cycle");

    m.def("canonicalize_matching",
        [](py::list edges, py::dict v_to_i_dict) {
            Matching m = py_to_matching(edges);
            uint8_t v_to_i[256] = {};
            for (auto item : v_to_i_dict) {
                int v = item.first.cast<int>();
                int i = item.second.cast<int>();
                v_to_i[v] = static_cast<uint8_t>(i);
            }
            auto result = canonicalize_matching(m, v_to_i);
            py::list out;
            for (int k = 0; k < result.size(); k++) {
                auto [a, b] = result[k];
                out.append(py::make_tuple(static_cast<int>(a),
                                          static_cast<int>(b)));
            }
            return out;
        }, "Canonicalize matching to index space");

    // --- alpha ---
    m.def("has_singleton_cycle",
        [](py::list edges, py::dict req_dict, int max_vertex) {
            Edge evec[64];
            int n_edges = 0;
            for (auto item : edges) {
                auto t = item.cast<py::tuple>();
                evec[n_edges++] = {t[0].cast<uint8_t>(), t[1].cast<uint8_t>()};
            }
            uint8_t req[256] = {};
            for (auto item : req_dict) {
                req[item.first.cast<int>()] = item.second.cast<uint8_t>();
            }
            return has_singleton_cycle(evec, n_edges, req, max_vertex);
        }, "Check for singleton cycles in crossing subset");

    m.def("alpha_of_crossings",
        [](py::list edges, py::dict req_dict, py::set vmatch_set,
           int max_vertex) {
            Edge evec[64];
            int n_edges = 0;
            for (auto item : edges) {
                auto t = item.cast<py::tuple>();
                evec[n_edges++] = {t[0].cast<uint8_t>(), t[1].cast<uint8_t>()};
            }
            // Build req from dict. Note: req_arr[v]==1 <=> in_vmatch[v].
            uint8_t req[256] = {};
            for (auto item : req_dict)
                req[item.first.cast<int>()] = item.second.cast<uint8_t>();

            auto alpha = alpha_of_crossings(evec, n_edges, req, max_vertex);
            py::set result;
            for (int k = 0; k < alpha.size(); k++) {
                auto [u, v] = alpha[k];
                result.add(py::make_tuple(static_cast<int>(u),
                                          static_cast<int>(v)));
            }
            return result;
        }, "Compute alpha matching from crossings");

    // --- compose ---
    m.def("compose_parallel_from_file",
        [](const std::string& path, int workers, bool verbose,
           const std::string& ckpt_path) {
            ComposeOptions opts;
            opts.n_workers = workers;
            opts.verbose = verbose;
            opts.checkpoint_path = ckpt_path;
            return compose_parallel(path, opts);
        },
        py::arg("path"),
        py::arg("workers") = 0,
        py::arg("verbose") = false,
        py::arg("checkpoint_path") = "",
        "Run compose from bucket file");

    // --- work_one_profile_L (for validation) ---
    m.def("work_one_profile_L",
        [](py::list prof_L_list,
           py::dict py_bucket_L, py::dict py_bucket_U,
           py::list py_bL, py::list py_bU,
           py::list py_crossings, int max_vertex) {

            // Convert profile.
            int n_bL = py::len(py_bL);
            uint8_t deg[32];
            for (int i = 0; i < n_bL; i++)
                deg[i] = prof_L_list[i].cast<uint8_t>();
            Profile prof_L = pack_profile(deg, n_bL);

            // Convert boundary lists.
            std::vector<Vertex> b_L_sorted, b_U_sorted;
            for (auto item : py_bL) b_L_sorted.push_back(item.cast<uint8_t>());
            for (auto item : py_bU) b_U_sorted.push_back(item.cast<uint8_t>());
            int n_bU = static_cast<int>(b_U_sorted.size());

            // Convert crossings.
            std::vector<Edge> crossings;
            for (auto item : py_crossings) {
                auto t = item.cast<py::tuple>();
                crossings.push_back(
                    {t[0].cast<uint8_t>(), t[1].cast<uint8_t>()});
            }
            auto norm = normalize_crossings(crossings, b_L_sorted, b_U_sorted);

            // Convert buckets.
            auto convert_bucket = [](py::dict py_b, int n_boundary) -> Bucket {
                Bucket b;
                for (auto item : py_b) {
                    auto prof_tuple = item.first.cast<py::tuple>();
                    uint8_t d[32];
                    for (int i = 0; i < n_boundary; i++)
                        d[i] = prof_tuple[i].cast<uint8_t>();
                    Profile prof = pack_profile(d, n_boundary);

                    auto entries_list = item.second.cast<py::list>();
                    std::vector<BucketEntry> entries;
                    for (auto e : entries_list) {
                        auto etup = e.cast<py::tuple>();
                        auto ps = etup[0].cast<py::frozenset>();
                        Matching matching;
                        for (auto pair : ps) {
                            auto ptup = pair.cast<py::tuple>();
                            if (py::len(ptup) == 2) {
                                uint8_t u = ptup[0].cast<uint8_t>();
                                uint8_t v = ptup[1].cast<uint8_t>();
                                matching.push(u, v);
                            }
                        }
                        matching.sort();
                        int64_t count = etup[1].cast<int64_t>();
                        entries.push_back({matching, count});
                    }
                    b[prof] = std::move(entries);
                }
                return b;
            };

            Bucket bucket_L = convert_bucket(py_bucket_L, n_bL);
            Bucket bucket_U = convert_bucket(py_bucket_U, n_bU);

            ProfUCache cache(50000);
            return work_one_profile_L(
                prof_L, bucket_L, bucket_U,
                b_L_sorted, b_U_sorted, norm, max_vertex, cache);
        },
        "Run one profile_L task (for validation)");
}
