// The Deja Vu1 app on a Mac. It starts Deja Vu1 and stays in the Dock while it runs.
//
// macOS 15 and newer let a program talk to devices at home once somebody has
// pressed Allow, and they remember that for the app that started it. A script
// can't ask, and what Terminal starts loses its access when Terminal quits. So
// everything runs as a child of this app, and the app ends with it.
//
// start_icon.py writes the start file and puts the app in place; build.sh makes
// the app again after a change here.

#import <Cocoa/Cocoa.h>

static NSString *const kStartFile = @"Library/Application Support/Deja Vu1/start.sh";
static NSString *const kInstallLine = @"curl -fsSL https://deja-vu1.pages.dev/install.sh | sh";

@interface DejaVu1 : NSObject <NSApplicationDelegate>
@property(strong) NSTask *server;
@property(strong) id<NSObject> activity;
@property BOOL fromLink;
@property BOOL quitting;
@property(strong) NSDate *asked;
@end

@implementation DejaVu1

- (NSTask *)taskWith:(NSArray<NSString *> *)arguments {
  NSTask *task = [NSTask new];
  NSString *file = [NSHomeDirectory() stringByAppendingPathComponent:kStartFile];
  task.launchPath = @"/bin/sh";
  task.arguments = [@[ file ] arrayByAddingObjectsFromArray:arguments];
  task.standardInput = [NSFileHandle fileHandleWithNullDevice];
  return task;
}

- (void)applicationWillFinishLaunching:(NSNotification *)note {
  // Deja Vu1 doesn't start with the computer, also when macOS reopens the
  // apps that were running.
  [NSApp disableRelaunchOnLogin];
  // Without a window macOS would slow the app down after a while.
  self.activity = [NSProcessInfo.processInfo
      beginActivityWithOptions:NSActivityUserInitiatedAllowingIdleSystemSleep
                        reason:@"Shows what the printer is doing"];

  NSMenu *menu = [NSMenu new];
  [menu addItemWithTitle:@"Open Deja Vu1" action:@selector(openPage:) keyEquivalent:@"o"].target =
      self;
  [menu addItem:NSMenuItem.separatorItem];
  [menu addItemWithTitle:@"Hide Deja Vu1" action:@selector(hide:) keyEquivalent:@"h"];
  [menu addItemWithTitle:@"Quit Deja Vu1" action:@selector(terminate:) keyEquivalent:@"q"];
  NSMenuItem *holder = [NSMenuItem new];
  holder.submenu = menu;
  NSApp.mainMenu = [NSMenu new];
  [NSApp.mainMenu addItem:holder];
}

// The Start button on the offline page opens deja-vu1://start. The address is
// not passed on, so a web page can start Deja Vu1 and nothing else.
- (void)application:(NSApplication *)app openURLs:(NSArray<NSURL *> *)urls {
  self.fromLink = YES;
}

- (void)applicationDidFinishLaunching:(NSNotification *)note {
  NSMutableArray *arguments = [NSMutableArray arrayWithObject:@"--app"];
  if (self.fromLink) [arguments addObject:@"--from-link"];
  for (NSString *word in [NSProcessInfo.processInfo.arguments
           subarrayWithRange:NSMakeRange(1, NSProcessInfo.processInfo.arguments.count - 1)])
    if ([word hasPrefix:@"--"]) [arguments addObject:word];

  [self start:arguments];
}

- (void)start:(NSArray<NSString *> *)arguments {
  self.server = [self taskWith:arguments];
  DejaVu1 *me = self;
  self.server.terminationHandler = ^(NSTask *task) {
    dispatch_async(dispatch_get_main_queue(), ^{
      [me endedWith:task.terminationStatus];
    });
  };
  NSError *error = nil;
  if (![self.server launchAndReturnError:&error]) [self endedWith:1];
}

- (void)endedWith:(int)status {
  self.server = nil;
  if (self.quitting) {
    [NSApp replyToApplicationShouldTerminate:YES];
    return;
  }
  // Somebody who opens it while it is stopping wants it back.
  if (!status && self.asked && self.asked.timeIntervalSinceNow > -4) {
    self.asked = nil;
    [self start:@[ @"--app" ]];
    return;
  }
  if (status) [self explain];
  [NSApp terminate:nil];
}

- (void)explain {
  NSAlert *alert = [NSAlert new];
  alert.messageText = @"Deja Vu1 couldn’t start";
  alert.informativeText =
      [NSString stringWithFormat:
                    @"Its folder was moved or deleted, or macOS keeps Deja Vu1 out of it.\n\nTo "
                    @"repair it, open Terminal, paste this line and press Return. Your settings "
                    @"stay.\n\n%@",
                    kInstallLine];
  [alert addButtonWithTitle:@"Copy the Line and Open Terminal"];
  [alert addButtonWithTitle:@"Close"];
  [NSApp activateIgnoringOtherApps:YES];
  if ([alert runModal] != NSAlertFirstButtonReturn) return;
  [NSPasteboard.generalPasteboard clearContents];
  [NSPasteboard.generalPasteboard setString:kInstallLine forType:NSPasteboardTypeString];
  [NSTask launchedTaskWithLaunchPath:@"/usr/bin/open" arguments:@[ @"-a", @"Terminal" ]];
}

- (void)openPage:(id)sender {
  [[self taskWith:@[ @"--open" ]] launchAndReturnError:nil];
}

- (BOOL)applicationShouldHandleReopen:(NSApplication *)app hasVisibleWindows:(BOOL)windows {
  self.asked = [NSDate date];
  [self openPage:nil];
  return NO;
}

- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)app {
  if (!self.server.running) return NSTerminateNow;
  self.quitting = YES;
  pid_t pid = self.server.processIdentifier;
  [self.server terminate];
  dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 12 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
    kill(pid, SIGKILL);
  });
  return NSTerminateLater;
}

@end

int main(void) {
  @autoreleasepool {
    DejaVu1 *deja = [DejaVu1 new];
    NSApplication.sharedApplication.delegate = deja;
    [NSApp run];
  }
  return 0;
}
