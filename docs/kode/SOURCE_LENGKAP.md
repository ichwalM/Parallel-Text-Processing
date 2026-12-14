# Source lengkap dengan nomor baris

Seluruh kode berikut diambil verbatim dari empat file src; nomor baris ditampilkan oleh viewer HTML dan metadata indeks.

## src/wordcount.hpp

SHA-256: `7da4aa7ce23eb4aa6d0f16216bb12ca095f8ed4d535fdcccc97bf38cdd2aeea8`

```cpp
#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <sched.h>

namespace wc {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
using Counts = std::unordered_map<std::string, uint64_t>;
inline double seconds(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double>(b - a).count();
}
inline const std::unordered_set<std::string> STOPWORDS = {

    "the", "and", "that", "have", "for", "not", "with", "you", "this", "but",
    "his", "from", "they", "say", "her", "she", "will", "one", "all", "would",
    "there", "their", "what", "out", "about", "who", "get", "which", "when",
    "make", "can", "like", "time", "just", "him", "know", "take", "into",
    "year", "your", "good", "some", "could", "them", "see", "other", "than",
    "then", "now", "look", "only", "come", "its", "over", "think", "also",
    "back", "after", "use", "two", "how", "our", "work", "first", "well",
    "way", "even", "new", "want", "because", "any", "these", "give", "day",
    "most", "was", "were", "are", "been", "being", "had", "has", "did", "does",
    "doing", "should", "may", "might", "must", "shall", "very", "much", "more",
    "such", "upon", "before", "where", "here", "through", "down", "still",
    "under", "while", "great", "little", "own", "man", "men", "said", "made",
    "came", "went", "never", "too", "every", "without", "again", "those",
    "both", "same", "between", "against", "long", "many", "found"

};
struct Options {
    fs::path directory = "Dataset/pg19_all", counts_path, metrics_path;
    int workers = 4, chunk = 4;
    std::string schedule = "dynamic";
};
inline Options options(int argc, char** argv, bool openmp = false) {
    Options o;
    int i = 1;
    if (i < argc && std::string(argv[i]).rfind("--", 0) != 0) o.directory = argv[i++];
    if (openmp && i < argc && std::string(argv[i]).rfind("--", 0) != 0) o.workers = std::stoi(argv[i++]);
    while (i < argc) {
        std::string key = argv[i++];
        if (i == argc) throw std::runtime_error("Nilai opsi tidak tersedia: " + key);
        std::string value = argv[i++];
        if (key == "--counts") o.counts_path = value;
        else if (key == "--metrics") o.metrics_path = value;
        else if (key == "--schedule" && openmp) o.schedule = value;
        else if (key == "--chunk" && openmp) o.chunk = std::stoi(value);
        else throw std::runtime_error("Opsi tidak dikenal: " + key);
    }
    if (o.workers < 1 || o.chunk < 1) throw std::runtime_error("Worker/chunk harus positif");
    if (o.schedule != "dynamic" && o.schedule != "static" && o.schedule != "guided")
        throw std::runtime_error("Schedule harus static, dynamic, atau guided");
    if (!o.counts_path.empty() && !o.metrics_path.empty() &&
        fs::absolute(o.counts_path).lexically_normal() == fs::absolute(o.metrics_path).lexically_normal())
        throw std::runtime_error("Berkas counts dan metrics harus berbeda");
    return o;
}
inline std::vector<fs::path> discover(const fs::path& dir) {
    std::vector<fs::path> files;
    for (const auto& e : fs::recursive_directory_iterator(dir))
        if (e.is_regular_file() && e.path().extension() == ".txt") files.push_back(e.path());
    std::sort(files.begin(), files.end());
    if (files.empty()) throw std::runtime_error("Tidak ada file .txt: " + dir.string());
    return files;
}
struct alignas(64) Worker {
    uint64_t files = 0, bytes = 0, words = 0, errors = 0;
    double compute_sec = 0;
    int cpu_start = -1, cpu_end = -1;
};
inline void process_file(const fs::path& path, std::string& buffer, Counts& counts, Worker& w) {
    try {
        std::ifstream f(path, std::ios::binary | std::ios::ate);
        if (!f) throw std::runtime_error("open");
        auto n = f.tellg();
        if (n < 0) throw std::runtime_error("tellg");
        f.seekg(0);
        buffer.resize(static_cast<size_t>(n));
        if (n > 0 && !f.read(buffer.data(), n)) throw std::runtime_error("read");
        w.files++;
        w.bytes += static_cast<uint64_t>(n);
        std::string word;
        word.reserve(32);
        auto flush = [&]() {
            if (word.size() >= 3 && STOPWORDS.find(word) == STOPWORDS.end()) {
                counts[word]++;
                w.words++;
            }
            word.clear();
        };
        // Kontrak eksplisit ASCII: huruf beraksen UTF-8 menjadi pemisah byte.
        for (unsigned char ch : buffer) {
            if (ch >= 'A' && ch <= 'Z') word.push_back(static_cast<char>(ch + ('a' - 'A')));
            else if (ch >= 'a' && ch <= 'z') word.push_back(static_cast<char>(ch));
            else if (!word.empty()) flush();
        }
        if (!word.empty()) flush();
    } catch (...) { w.errors++; }
}
inline void check_workers(const std::vector<Worker>& workers) {
    uint64_t errors = 0;
    for (const auto& w : workers) errors += w.errors;
    if (errors) throw std::runtime_error("Gagal memproses " + std::to_string(errors) + " file; hasil ditolak");
}
inline void merge(Counts& global, const Counts& local) {
    for (const auto& kv : local) global[kv.first] += kv.second;
}
struct Timings { double scan = 0, compute = 0, aggregation = 0, export_sec = 0, pipeline = 0; };
inline void export_counts(const Counts& counts, const fs::path& path) {
    if (path.empty()) return;
    std::vector<const Counts::value_type*> sorted;
    sorted.reserve(counts.size());
    for (const auto& kv : counts) sorted.push_back(&kv);
    std::sort(sorted.begin(), sorted.end(), [](auto a, auto b) { return a->first < b->first; });
    std::ofstream out(path, std::ios::binary);
    if (!out) throw std::runtime_error("Tidak bisa menulis counts: " + path.string());
    for (auto kv : sorted) out << kv->first << '\t' << kv->second << '\n';
    out.close();
    if (!out) throw std::runtime_error("Penulisan counts gagal");
}
inline void report(const std::string& paradigm, const Options& o, int requested,
                   const Counts& counts, const std::vector<Worker>& workers, const Timings& t) {
    check_workers(workers);
    uint64_t files = 0, bytes = 0, words = 0;
    for (const auto& w : workers) { files += w.files; bytes += w.bytes; words += w.words; }
    uint64_t sum = 0;
    for (const auto& kv : counts) sum += kv.second;
    if (sum != words) throw std::runtime_error("Jumlah frekuensi tidak sama dengan total kata");
    auto write = [&](std::ostream& out) {
        out << std::setprecision(12) << "{\n  \"schema_version\": 1,\n  \"paradigm\": \"" << paradigm
            << "\",\n  \"requested_workers\": " << requested << ",\n  \"actual_workers\": " << workers.size()
            << ",\n  \"schedule\": \"" << (paradigm == "OpenMP" ? o.schedule : (paradigm == "MPI" ? "cyclic" : "serial"))
            << "\",\n  \"chunk\": " << (paradigm == "OpenMP" ? o.chunk : 0)
            << ",\n  \"files\": " << files << ",\n  \"bytes\": " << bytes << ",\n  \"valid_words\": " << words
            << ",\n  \"unique_words\": " << counts.size()
            << ",\n  \"scan_sec\": " << t.scan << ",\n  \"compute_sec\": " << t.compute
            << ",\n  \"aggregation_sec\": " << t.aggregation << ",\n  \"kernel_sec\": " << t.compute + t.aggregation
            << ",\n  \"sort_export_sec\": " << t.export_sec << ",\n  \"pipeline_sec\": " << t.pipeline << ",\n  \"workers\": [";
        for (size_t i = 0; i < workers.size(); ++i) {
            const auto& w = workers[i];
            if (i) out << ',';
            out << "\n    {\"id\":" << i << ",\"files\":" << w.files << ",\"bytes\":" << w.bytes
                << ",\"words\":" << w.words << ",\"errors\":" << w.errors << ",\"compute_sec\":" << w.compute_sec
                << ",\"cpu_start\":" << w.cpu_start << ",\"cpu_end\":" << w.cpu_end << '}';
        }
        out << "\n  ]\n}\n";
    };
    if (!o.metrics_path.empty()) {
        std::ofstream out(o.metrics_path);
        if (!out) throw std::runtime_error("Tidak bisa menulis metrics");
        write(out); out.close();
        if (!out) throw std::runtime_error("Penulisan metrics gagal");
    }
    write(std::cout);
}
} // namespace wc
```

## src/serial.cpp

SHA-256: `c3745f9ad8fd77289415e8f8ac4e48e52f1f2d1232a9cec8cc09180415c28e99`

```cpp
#include "wordcount.hpp"
int main(int argc, char** argv) {
    try {
        const auto o = wc::options(argc, argv);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        const auto scan_end = wc::Clock::now();
        wc::Counts counts;
        std::vector<wc::Worker> workers(1);
        auto& w = workers[0];
        w.cpu_start = sched_getcpu();
        counts.reserve(200000);
        std::string buffer;
        for (const auto& path : files) wc::process_file(path, buffer, counts, w);
        const auto compute_end = wc::Clock::now();
        w.compute_sec = wc::seconds(scan_end, compute_end);
        w.cpu_end = sched_getcpu();
        wc::check_workers(workers);
        wc::export_counts(counts, o.counts_path);
        const auto end = wc::Clock::now();
        wc::report("Serial", o, 1, counts, workers, {wc::seconds(begin, scan_end),
            wc::seconds(scan_end, compute_end), 0, wc::seconds(compute_end, end), wc::seconds(begin, end)});
        return 0;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
```

## src/openmp.cpp

SHA-256: `30f7a4b9d163ecd5111ff138ddb4dda7b461e59e8aab636bcd3e2732ddf709ba`

```cpp
#include "wordcount.hpp"
#include <omp.h>
int main(int argc, char** argv) {
    try {
        const auto o = wc::options(argc, argv, true);
        omp_set_dynamic(0);
        omp_set_num_threads(o.workers);
        // static,0 = blok kontigu; static dengan --chunk sengaja tidak digunakan.
        omp_set_schedule(o.schedule == "static" ? omp_sched_static :
            (o.schedule == "guided" ? omp_sched_guided : omp_sched_dynamic), o.schedule == "static" ? 0 : o.chunk);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        const auto scan_end = wc::Clock::now();
        std::vector<wc::Counts> maps(o.workers);
        std::vector<wc::Worker> workers(o.workers);
        int actual = 0;
        #pragma omp parallel
        {
            const int tid = omp_get_thread_num();
            #pragma omp single
            actual = omp_get_num_threads();
            auto& w = workers[tid];
            const auto worker_start = wc::Clock::now();
            w.cpu_start = sched_getcpu();
            maps[tid].reserve(200000);
            std::string buffer;
            #pragma omp for schedule(runtime) nowait
            for (size_t i = 0; i < files.size(); ++i)
                wc::process_file(files[i], buffer, maps[tid], w);
            w.compute_sec = wc::seconds(worker_start, wc::Clock::now());
            w.cpu_end = sched_getcpu();
        }
        const auto compute_end = wc::Clock::now();
        workers.resize(actual);
        wc::check_workers(workers);
        wc::Counts counts = std::move(maps[0]);
        for (int t = 1; t < actual; ++t) { wc::merge(counts, maps[t]); maps[t].clear(); }
        const auto agg_end = wc::Clock::now();
        wc::export_counts(counts, o.counts_path);
        const auto end = wc::Clock::now();
        wc::report("OpenMP", o, o.workers, counts, workers, {wc::seconds(begin, scan_end),
            wc::seconds(scan_end, compute_end), wc::seconds(compute_end, agg_end),
            wc::seconds(agg_end, end), wc::seconds(begin, end)});
        return 0;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
```

## src/mpi_wordcount.cpp

SHA-256: `3347b59c89460b0097fde7b4bb31a00afe359ba38cf4b891f2ff893bb35bbcec`

```cpp
#include "wordcount.hpp"
#include <mpi.h>
#include <sstream>

// Transfer payload dalam potongan; ukuran pesan tidak diturunkan langsung ke int.
static void send_payload(const std::string& payload) {
    uint64_t n = payload.size();
    MPI_Send(&n, 1, MPI_UINT64_T, 0, 0, MPI_COMM_WORLD);
    for (uint64_t offset = 0; offset < n;) {
        int chunk = static_cast<int>(std::min<uint64_t>(n - offset, 64 * 1024 * 1024));
        MPI_Send(payload.data() + offset, chunk, MPI_CHAR, 0, 1, MPI_COMM_WORLD);
        offset += chunk;
    }
}
static void receive_merge(int rank, wc::Counts& counts) {
    uint64_t n = 0;
    MPI_Recv(&n, 1, MPI_UINT64_T, rank, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    std::string payload(n, '\0');
    for (uint64_t offset = 0; offset < n;) {
        int chunk = static_cast<int>(std::min<uint64_t>(n - offset, 64 * 1024 * 1024));
        MPI_Recv(payload.data() + offset, chunk, MPI_CHAR, rank, 1, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        offset += chunk;
    }
    std::istringstream in(payload);
    std::string word;
    uint64_t count;
    while (in >> word >> count) counts[word] += count;
    if (!in.eof()) throw std::runtime_error("Payload MPI tidak valid");
}
int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);
    int rank = 0, size = 1;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    try {
        const auto o = wc::options(argc, argv);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        MPI_Barrier(MPI_COMM_WORLD);
        const auto scan_end = wc::Clock::now();
        wc::Counts counts;
        wc::Worker local;
        local.cpu_start = sched_getcpu();
        const auto worker_start = wc::Clock::now();
        counts.reserve(200000);
        std::string buffer;
        for (size_t i = static_cast<size_t>(rank); i < files.size(); i += static_cast<size_t>(size))
            wc::process_file(files[i], buffer, counts, local);
        local.compute_sec = wc::seconds(worker_start, wc::Clock::now());
        local.cpu_end = sched_getcpu();
        MPI_Barrier(MPI_COMM_WORLD);
        const auto compute_end = wc::Clock::now();
        // Reduksi error, pengumpulan statistik, serialisasi, dan merge termasuk agregasi.
        uint64_t errors = 0;
        MPI_Allreduce(&local.errors, &errors, 1, MPI_UINT64_T, MPI_SUM, MPI_COMM_WORLD);
        if (errors) throw std::runtime_error("Pembacaan file MPI gagal; hasil ditolak");
        std::vector<wc::Worker> workers;
        if (rank == 0) workers.resize(size);
        // Worker adalah trivially copyable; pengujian dibatasi satu host/toolchain yang sama.
        MPI_Gather(&local, sizeof(wc::Worker), MPI_BYTE, rank == 0 ? workers.data() : nullptr,
                   sizeof(wc::Worker), MPI_BYTE, 0, MPI_COMM_WORLD);
        if (rank == 0) {
            for (int src = 1; src < size; ++src) receive_merge(src, counts);
            const auto agg_end = wc::Clock::now();
            wc::export_counts(counts, o.counts_path);
            const auto end = wc::Clock::now();
            wc::report("MPI", o, size, counts, workers, {wc::seconds(begin, scan_end),
                wc::seconds(scan_end, compute_end), wc::seconds(compute_end, agg_end),
                wc::seconds(agg_end, end), wc::seconds(begin, end)});
        } else {
            std::ostringstream out;
            for (const auto& kv : counts) out << kv.first << ' ' << kv.second << '\n';
            send_payload(out.str());
        }
        MPI_Finalize();
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
}
```
