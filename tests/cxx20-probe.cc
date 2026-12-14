#include <cstdio>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

static_assert(sizeof(void*) == 4 && sizeof(long) == 4);

const std::string message = "pTOS hosted C++20 runtime initialization and unwinding";

struct Finalizer
{
    ~Finalizer() { std::puts("C++20 global destructor ran"); }
};

Finalizer finalizer;

struct Cleanup
{
    bool& ran;
    ~Cleanup() { ran = true; }
};

static void dispatch()
{
    std::span chars(message.data(), message.size());
    throw std::runtime_error(std::string(chars.begin(), chars.end()));
}

extern "C" int main()
{
    bool destroyed = false;
    try
    {
        Cleanup cleanup{destroyed};
        dispatch();
    }
    catch (const std::runtime_error& error)
    {
        std::vector<std::string> messages{error.what()};
        std::ostringstream stream;
        stream << messages.front();
        return destroyed && message == stream.str() ? 0 : 1;
    }
}
