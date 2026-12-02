from fake import Fake, NSObject, _Thread
NSThread = _Thread
NSTimer = NSAutoreleasePool = NSIndexSet = NSAttributedString = NSURL = NSUserDefaults = Fake()
def NSMakeRect(*a): return a
