import arcade

from dungeon.config import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE
from dungeon.menu import ContractMenuView


class DungeonWindow(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        self.show_view(ContractMenuView(0, 25, won=False))


def main():
    DungeonWindow()
    arcade.run()


if __name__ == "__main__":
    main()
