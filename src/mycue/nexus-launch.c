// Consumes launchd's IOKit attach event, then execs the given command.
//
// launchd starts a job whose plist has a com.apple.iokit.matching LaunchEvent
// when the device appears, but unless the job takes the event off the stream,
// launchd starts it again every time it exits. This drains the event and
// replaces itself with argv[1..].
//
//   nexus-launch /path/to/python -m myapp
#include <dispatch/dispatch.h>
#include <stdio.h>
#include <unistd.h>
#include <xpc/xpc.h>

int main(int argc, char *argv[]) {
  if (argc < 2) {
    fprintf(stderr, "usage: %s command [args...]\n", argv[0]);
    return 64;
  }
  dispatch_semaphore_t got = dispatch_semaphore_create(0);
  xpc_set_event_stream_handler("com.apple.iokit.matching",
                               dispatch_get_global_queue(0, 0),
                               ^(xpc_object_t event) {
                                 (void)event;
                                 dispatch_semaphore_signal(got);
                               });
  // Launched by hand there is no event, so carry on after a short wait.
  dispatch_semaphore_wait(got, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC));
  execv(argv[1], &argv[1]);
  perror("execv");
  return 1;
}
