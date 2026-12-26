DEBUG = False

def a(): pass
def b(): pass

def run():
    if DEBUG:
        a()
    else:
        b()

run()
