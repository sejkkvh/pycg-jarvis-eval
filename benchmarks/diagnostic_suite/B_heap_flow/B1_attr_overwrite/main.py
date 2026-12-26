def a(): pass
def b(): pass

class Box:
    def __init__(self):
        self.cb = a

box = Box()
box.cb = b
box.cb()
