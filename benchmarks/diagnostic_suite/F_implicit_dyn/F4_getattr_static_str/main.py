class Service:
    def target(self):
        pass
    def other(self):
        pass

s = Service()
getattr(s, "target")()
