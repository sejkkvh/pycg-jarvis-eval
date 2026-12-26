from dataclasses import dataclass, field

def a(): pass
def make_cb():
    return a

@dataclass
class Cfg:
    cb: object = field(default_factory=make_cb)

c = Cfg()
c.cb()
