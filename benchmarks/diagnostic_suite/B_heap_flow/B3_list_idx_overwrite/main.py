def a(): pass
def b(): pass

arr = [a]
arr[0] = b
arr[0]()
