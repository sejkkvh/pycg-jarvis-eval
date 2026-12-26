class Mgr:
    def __enter__(self):
        return self
    def work(self):
        pass
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

with Mgr() as m:
    m.work()
