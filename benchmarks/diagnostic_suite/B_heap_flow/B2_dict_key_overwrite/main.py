def a(): pass
def b(): pass

d = {}
d["k"] = a
d["k"] = b
d["k"]()
