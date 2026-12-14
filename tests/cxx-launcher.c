#include <mint/osbind.h>
#include <stdio.h>

int main(void)
{
    char *args[] = {"C:\\PROBE.TOS", NULL};
    char *env[] = {NULL};

    puts("C++20 launcher: BEGIN");
    long status = Pexecve(0, args[0], args, env);
    printf("C++20 launcher: exit status %ld\n", status);
    return status != 0;
}
