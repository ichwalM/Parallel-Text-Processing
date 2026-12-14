#include "wordcount.hpp"
#include <omp.h>
// Membagi file ke beberapa thread dengan map lokal, lalu menggabungkan hasilnya.
// Argumen: [direktori] [thread] [--schedule static|dynamic|guided] [--chunk N].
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
        // Region paralel sudah selesai; merge map dilakukan sekuensial tanpa critical.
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
