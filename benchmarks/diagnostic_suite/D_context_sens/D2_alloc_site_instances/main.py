def a(): pass
def b(): pass

class Box:
    def __init__(self, f):
        self.f = f

b1 = Box(a)
b2 = Box(b)
b1.f()
