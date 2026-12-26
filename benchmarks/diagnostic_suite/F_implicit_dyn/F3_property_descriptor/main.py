def on_get(): pass
def on_set(): pass

class Item:
    @property
    def val(self):
        on_get()
        return 1
    @val.setter
    def val(self, v):
        on_set()

it = Item()
_ = it.val
it.val = 2
