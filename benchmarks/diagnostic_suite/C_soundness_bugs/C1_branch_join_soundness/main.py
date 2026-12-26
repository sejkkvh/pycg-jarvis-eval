def a(): pass
def b(): pass

def run(flag):
    if flag:
        fn = a
    else:
        fn = b
    fn()

run(True)
run(False)
