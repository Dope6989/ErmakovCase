/* Is the computer ready to run the training environment?
 *
 * Build:  gcc -Wall check_env.c -o check_env
 * Input:  docker port memory disk
 *   docker - Docker installed (0 or 1)
 *   port   - free port for Moodle (1024..65535)
 *   memory - free RAM in GB
 *   disk   - free disk space in GB
 */
#include <stdio.h>

int main(void) {
    int docker, port, memory, disk;

    printf("docker port memory disk: ");
    if (scanf("%d %d %d %d", &docker, &port, &memory, &disk) != 4) {
        printf("ERROR: need four numbers\n");
        return 1;
    }

    /* docker is a flag (only 0 or 1); memory and disk cannot be negative. */
    if ((docker != 0 && docker != 1) || memory < 0 || disk < 0) {
        printf("ERROR\n");
        return 1;
    }

    if (docker == 1 && port >= 1024 && port <= 65535
            && memory >= 4 && disk >= 10) {
        printf("READY\n");
    } else if (docker == 0) {
        printf("NOT READY: no docker\n");
    } else if (port < 1024 || port > 65535) {
        printf("NOT READY: bad port\n");
    } else if (memory < 4) {
        printf("NOT READY: low memory\n");
    } else {
        printf("NOT READY: low disk\n");
    }

    return 0;
}
