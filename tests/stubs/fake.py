"""Stand-ins for PyObjC so the window logic can run under Python 3 on any OS."""
class Fake(object):
    log = []
    def __init__(self, name='obj'): self._name = name; self._sel = -1; self._val = None; self._modal = []
    def __getattr__(self, name):
        def f(*a, **k):
            Fake.log.append(name)
            if name == 'selectedRow': return self._sel
            if name == 'runModal': return Fake.modal.pop(0) if Fake.modal else 1001
            if name == 'stringValue': return Fake.typed.pop(0) if Fake.typed else u''
            if name == 'identifier': return self._name
            if name in ('isVisible',): return True
            if name in ('isMiniaturized',): return False
            if name == 'action': return self._name
            return Fake(name)
        return f
    def __call__(self, *a, **k): return Fake()
Fake.modal = []; Fake.typed = []
class NSObject(object):
    @classmethod
    def alloc(cls): return cls.__new__(cls)
    def init(self): return self
    def performSelectorOnMainThread_withObject_waitUntilDone_(self, sel, obj, wait):
        getattr(self, sel.replace(':', '_'))(obj)
class _Thread(object):
    @staticmethod
    def detachNewThreadSelector_toTarget_withObject_(sel, target, obj):
        getattr(target, sel.replace(':', '_'))(obj)
class _Col(object):
    @classmethod
    def alloc(cls): return cls()
    def initWithIdentifier_(self, i): self.i = i; return self
    def identifier(self): return self.i
    def __getattr__(self, n): return lambda *a, **k: Fake()
