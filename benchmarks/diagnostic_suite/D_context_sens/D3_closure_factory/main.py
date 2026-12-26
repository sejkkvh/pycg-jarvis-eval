def a(): pass
def b(): pass

def make(fn):
    def inner():
        fn()
    return inner

c1 = make(a)
c2 = make(b)
c1()
