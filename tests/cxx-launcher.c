#include <mint/osbind.h>
#include <stdio.h>

int main(void)
{
    char *args[] = {"C:\\PROBE.TOS", NULL};
    char *env[] = {NULL};

    puts("C++20 launcher: BEGIN");
    long status = Pexecve(0, args[0], args, env);
    printf("C++20 launcher: baseline exit status %ld\n", status);
    if (status != 0)
        return 1;

    args[0] = "C:\\RUNTIME.TOS";
    status = Pexecve(0, args[0], args, env);
    printf("C++20 launcher: runtime exit status %ld\n", status);
    return status != 0;
}
