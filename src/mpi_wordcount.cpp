#include "wordcount.hpp"
#include <mpi.h>
#include <sstream>

// Transfer payload dalam potongan; ukuran pesan tidak diturunkan langsung ke int.
// Mengirim payload teks ke rank 0: panjang uint64_t, lalu potongan data maksimal 64 MiB.
static void send_payload(const std::string& payload) {
    uint64_t n = payload.size();
    MPI_Send(&n, 1, MPI_UINT64_T, 0, 0, MPI_COMM_WORLD);
    for (uint64_t offset = 0; offset < n;) {
        int chunk = static_cast<int>(std::min<uint64_t>(n - offset, 64 * 1024 * 1024));
        MPI_Send(payload.data() + offset, chunk, MPI_CHAR, 0, 1, MPI_COMM_WORLD);
        offset += chunk;
    }
}
// Menerima payload dari rank sumber dan menambahkan frekuensinya ke counts milik rank 0.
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
// Membagi indeks file secara siklik per rank, lalu menggabungkan hasil di rank 0.
// Argumen: [direktori] dan opsi ekspor; jumlah proses ditentukan oleh mpirun -np N.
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
