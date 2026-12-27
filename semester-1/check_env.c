#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* В одной строке должны быть ровно четыре целых числа. */
static int read_values(int values[4]) {
    char line[256];
    const char *spaces = " \t\r\n\v\f";

    if (!fgets(line, sizeof line, stdin)) {
        return 0;
    }
    if (!strchr(line, '\n') && !feof(stdin)) {
        return 0;  /* Строка не поместилась целиком. */
    }

    char *word = strtok(line, spaces);
    for (int i = 0; i < 4; ++i) {
        if (!word) {
            return 0;
        }
        char *end;
        errno = 0;
        long n = strtol(word, &end, 10);
        if (end == word || *end != '\0' || errno == ERANGE || n < INT_MIN || n > INT_MAX) {
            return 0;
        }
        values[i] = (int)n;
        word = strtok(NULL, spaces);
    }
    return word == NULL;
}

int main(void) {
    int values[4];
    if (!read_values(values)) {
        puts("ERROR");
        return 1;
    }
    int docker = values[0], port = values[1], memory = values[2], disk = values[3];
    if ((docker != 0 && docker != 1) || memory < 0 || disk < 0) {
        puts("ERROR");
        return 1;
    }

    /* Если причин несколько, сообщаем только первую по порядку блок-схемы. */
    if (docker == 0) {
        puts("NOT READY: no docker");
    } else if (port < 1024 || port > 65535) {
        puts("NOT READY: bad port");
    } else if (memory < 4) {
        puts("NOT READY: low memory");
    } else if (disk < 10) {
        puts("NOT READY: low disk");
    } else {
        puts("READY");
    }
    return 0;
}
