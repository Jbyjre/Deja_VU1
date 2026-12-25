#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
extern char **environ;
int main(void) {
  char me[PATH_MAX], real[PATH_MAX], run[PATH_MAX + 32];
  uint32_t size = sizeof me;
  if (_NSGetExecutablePath(me, &size) || !realpath(me, real)) return 1;
  snprintf(run, sizeof run, "%s/../Resources/run", dirname(real));
  char *argv[] = {"/bin/sh", run, NULL};
  pid_t pid;
  int status = 0;
  if (posix_spawn(&pid, "/bin/sh", NULL, NULL, argv, environ)) return 1;
  waitpid(pid, &status, 0);
  return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
