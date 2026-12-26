from typing import TYPE_CHECKING

def dead(): pass
def live(): pass

if TYPE_CHECKING:
    dead()

if (fn := live):
    fn()
