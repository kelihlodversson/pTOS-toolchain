#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <thread>
#include <mint/mintbind.h>

using namespace std::chrono;
using namespace std::chrono_literals;
namespace fs = std::filesystem;

thread_local int initialized = 17;
thread_local int zero;

struct ThreadExit
{
    bool* ran = nullptr;
    ~ThreadExit() { if (ran) *ran = true; }
};

thread_local ThreadExit on_exit;
thread_local std::string message = "per-thread dynamic initialization";

static bool threads()
{
    struct Result
    {
        bool blocked, timed_out, initial_values, destroyed;
        std::uintptr_t address;
    } result[2]{};

    std::mutex gate, ready_mutex;
    std::timed_mutex timed_gate;
    std::condition_variable ready;
    int arrivals = 0;
    std::atomic<unsigned> started{};
    std::unique_lock gate_lock(gate);
    std::unique_lock timed_lock(timed_gate);

    auto work = [&](Result& r) {
        started.fetch_add(1, std::memory_order_relaxed);
        const auto start = steady_clock::now();
        const bool got_lock = timed_gate.try_lock_for(20ms);
        if (got_lock)
            timed_gate.unlock();
        r.timed_out = !got_lock && steady_clock::now() - start >= 20ms;

        r.blocked = !gate.try_lock();
        if (!r.blocked)
            gate.unlock();
        {
            std::lock_guard lock(ready_mutex);
            ++arrivals;
            ready.notify_one();
        }
        std::lock_guard lock(gate);
        r.initial_values = initialized == 17 && zero == 0
                           && message == "per-thread dynamic initialization";
        r.address = reinterpret_cast<std::uintptr_t>(&initialized);
        initialized = 93;
        zero = 1;
        message.clear();
        on_exit.ran = &r.destroyed;
    };

    std::thread first([&] { work(result[0]); });
    std::thread second([&] { work(result[1]); });
    std::unique_lock lock(ready_mutex);
    const bool notified = ready.wait_for(lock, 2s, [&] { return arrivals == 2; });
    lock.unlock();
    timed_lock.unlock();
    gate_lock.unlock();
    first.join();
    second.join();

    for (const Result& r : result)
        if (!r.blocked || !r.timed_out || !r.initial_values || !r.destroyed
            || r.address == reinterpret_cast<std::uintptr_t>(&initialized))
        {
            std::printf("worker: contention=%d timeout=%d TLS initial=%d TLS destructor=%d\n",
                        r.blocked, r.timed_out, r.initial_values, r.destroyed);
            return false;
        }
    return notified && started.load(std::memory_order_relaxed) == 2
           && result[0].address != result[1].address
           && initialized == 17 && zero == 0 && message == "per-thread dynamic initialization";
}

static bool clocks()
{
    static_assert(steady_clock::is_steady);
    timeval original{};
    if (Tgettimeofday(&original, nullptr) != 0)
        return false;

    std::mutex mutex;
    std::condition_variable wait, ready;
    bool waiting = false;
    steady_clock::duration elapsed{};
    std::thread waiter([&] {
        std::unique_lock lock(mutex);
        const auto start = steady_clock::now();
        waiting = true;
        ready.notify_one();
        wait.wait_until(lock, start + 250ms, [] { return false; });
        elapsed = steady_clock::now() - start;
    });

    // The test runs on a disposable QEMU guest. Move its wall clock while
    // the other thread is blocked, then restore it after the timeout.
    std::unique_lock lock(mutex);
    ready.wait(lock, [&] { return waiting; });
    const auto steady_before = steady_clock::now();
    const auto realtime_before = system_clock::now();
    timeval shifted = original;
    shifted.tv_sec -= 300;
    const bool changed = Tsettimeofday(&shifted, nullptr) == 0;
    const auto steady_after = steady_clock::now();
    const auto realtime_after = system_clock::now();
    lock.unlock();
    waiter.join();
    const bool restored = Tsettimeofday(&original, nullptr) == 0;
    const auto sleep_start = steady_clock::now();
    std::this_thread::sleep_for(20ms);
    return changed && restored && realtime_before - realtime_after > 290s
           && steady_after >= steady_before && steady_after - steady_before < 5s
           && elapsed >= 250ms && elapsed < 5s && steady_clock::now() - sleep_start >= 20ms;
}

static bool filesystem()
{
    std::error_code error;
    const auto cwd = fs::current_path(error);
    if (error || !cwd.is_absolute() || !cwd.has_root_name())
        return false;

    const fs::path directory = fs::absolute("SDKTEST", error);
    if (error || directory != cwd / "SDKTEST"
        || fs::absolute(cwd.root_name().native() + "SDKTEST", error) != directory || error
        || fs::absolute("\\SDKTEST", error).generic_string()
           != (cwd.root_path() / "SDKTEST").generic_string() || error
        || !fs::create_directory(directory, error) || error)
        return false;

    const fs::path source = directory / "FILE.DAT";
    const fs::path renamed = directory / "MOVED.DAT";
    {
        std::ofstream out(source, std::ios::binary);
        out << "pTOS C++20\n";
        out.close();
        if (!out)
            return false;
    }
    if (!fs::is_regular_file(source, error) || error
        || fs::file_size(source, error) != 11 || error
        || fs::canonical(directory / ".." / "SDKTEST" / "FILE.DAT", error) != source || error)
        return false;

    fs::directory_iterator entry(directory, error);
    const fs::directory_iterator end;
    if (error || entry == end || entry->path() != source || !entry->is_regular_file(error) || error)
        return false;
    entry.increment(error);
    if (entry != end || error)
        return false;

    fs::rename(source, renamed, error);
    if (error || fs::file_size(source, error) != std::uintmax_t(-1)
        || error != std::errc::no_such_file_or_directory
        || fs::file_size(renamed, error) != 11 || error)
        return false;
    return fs::remove(renamed, error) && !error && fs::remove(directory, error) && !error;
}

extern "C" int main()
{
    if (!threads())
        std::puts("C++20 hosted runtime: FAIL threads or TLS");
    else if (!clocks())
        std::puts("C++20 hosted runtime: FAIL clocks");
    else if (!filesystem())
        std::puts("C++20 hosted runtime: FAIL filesystem");
    else
    {
        std::puts("C++20 hosted runtime: PASS");
        return 0;
    }
    return 1;
}
