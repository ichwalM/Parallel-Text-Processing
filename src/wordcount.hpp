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
// Mengembalikan selisih waktu a ke b dalam satuan detik.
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
// Opsi input/ekspor; workers, schedule, dan chunk digunakan oleh OpenMP.
struct Options {
    fs::path directory = "Dataset/pg19_all", counts_path, metrics_path;
    int workers = 4, chunk = 4;
    std::string schedule = "dynamic";
};
// Membaca direktori dan opsi dari argc/argv; openmp mengaktifkan opsi thread/scheduling.
// Mengembalikan Options, atau melempar error jika argumen yang diperiksa tidak valid.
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
// Mencari file .txt dalam dir secara rekursif dan mengembalikan daftar path terurut.
inline std::vector<fs::path> discover(const fs::path& dir) {
    std::vector<fs::path> files;
    for (const auto& e : fs::recursive_directory_iterator(dir))
        if (e.is_regular_file() && e.path().extension() == ".txt") files.push_back(e.path());
    std::sort(files.begin(), files.end());
    if (files.empty()) throw std::runtime_error("Tidak ada file .txt: " + dir.string());
    return files;
}
// Statistik per worker: file, byte, token valid, error, durasi, dan snapshot CPU.
struct alignas(64) Worker {
    uint64_t files = 0, bytes = 0, words = 0, errors = 0;
    double compute_sec = 0;
    int cpu_start = -1, cpu_end = -1;
};
// Membaca path, mengubah token ASCII ke lowercase, lalu menyaring panjang/stopwords.
// buffer dipakai ulang; counts dan w diperbarui untuk worker pemanggil.
// Jika pemrosesan gagal, w.errors ditambah agar hasil dapat ditolak oleh caller.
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
        // Hitung token yang lolos filter, lalu kosongkan word untuk token berikutnya.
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
// Memeriksa errors seluruh workers; melempar error jika ada pemrosesan yang gagal.
inline void check_workers(const std::vector<Worker>& workers) {
    uint64_t errors = 0;
    for (const auto& w : workers) errors += w.errors;
    if (errors) throw std::runtime_error("Gagal memproses " + std::to_string(errors) + " file; hasil ditolak");
}
// Menambahkan frekuensi local ke global; dipanggil tanpa penulisan bersamaan ke global.
inline void merge(Counts& global, const Counts& local) {
    for (const auto& kv : local) global[kv.first] += kv.second;
}
// Durasi fase dalam detik: scan, compute, agregasi, ekspor, dan total pipeline.
struct Timings { double scan = 0, compute = 0, aggregation = 0, export_sec = 0, pipeline = 0; };
// Menulis counts ke path sebagai TSV terurut alfabet; path kosong berarti dilewati.
// Format: kata<TAB>frekuensi<LF>. Direktori induk output harus sudah ada.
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
// Memeriksa total frekuensi lalu menulis metrik JSON ke terminal dan o.metrics_path.
// requested: worker diminta; workers: statistik aktual; t: durasi fase dari main.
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
