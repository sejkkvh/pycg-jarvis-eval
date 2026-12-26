def a(): pass
def b(): pass

class Box:
    def __init__(self, f):
        self.f = f

b1 = Box(a)
b2 = b1
b2.f = b
b1.f()
