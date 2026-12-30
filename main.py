"""Application entry point for Dungeon of Shadows."""

import arcade

from dungeon.config import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE
from dungeon.menu import ContractMenuView


class DungeonWindow(arcade.Window):
    """Main Arcade window for the dungeon game."""

    def __init__(self) -> None:
        """Implement __init__ behavior."""
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        self.show_view(ContractMenuView(0, 25, won=False))


def main() -> None:
    """Start the game application."""
    DungeonWindow()
    arcade.run()


if __name__ == "__main__":
    main()
