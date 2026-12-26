def a(): pass
def b(): pass
def c(): pass

def run():
    fn = a
    fn = b
    fn = c
    fn()

run()
