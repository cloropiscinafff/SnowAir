from fake import Fake, _Col
NSApplication=NSWindow=NSMenu=NSMenuItem=NSImage=NSImageView=NSImageCell=NSTextField=NSSecureTextField=NSButton=NSScrollView=NSProgressIndicator=NSFont=NSColor=NSBezierPath=NSAlert=NSWorkspace=Fake()
NSTableColumn = _Col
class _TV(Fake):
    @classmethod
    def alloc(cls): return cls('table')
    def initWithFrame_(self, f): return self
NSTableView = _TV
