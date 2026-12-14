#include "wordcount.hpp"
// Menjalankan word count berurutan dengan satu worker dan satu map frekuensi.
// Argumen: [direktori] [--counts file.tsv] [--metrics file.json].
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
