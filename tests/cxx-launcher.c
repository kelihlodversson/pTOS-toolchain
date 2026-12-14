#include <mint/osbind.h>
#include <stdio.h>

int main(void)
{
    static const char tail[2] = {0, 0};

    puts("C++20 launcher: BEGIN");
    long status = Pexec(0, "C:\\PROBE.TOS", tail, 0);
    printf("C++20 launcher: exit status %ld\n", status);
    return status != 0;
}
