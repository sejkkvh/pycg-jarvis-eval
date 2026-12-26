def a(): pass
def b(): pass

class Holder:
    def __init__(self):
        self.cb = a
    def update(self):
        self.cb = b
    def fire(self):
        self.cb()

h = Holder()
h.update()
h.fire()
