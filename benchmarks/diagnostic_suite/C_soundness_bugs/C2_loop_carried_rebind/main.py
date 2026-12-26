def a(): pass
def b(): pass

def run():
    fn = a
    for _ in [0, 1]:
        fn()
        fn = b

run()
