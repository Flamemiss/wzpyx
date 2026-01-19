# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

"五张牌" (Five Cards) is a multiplayer card game built with Python and pygame. The game supports both single-player mode (vs AI) and networked multiplayer mode (LAN-based).

## Running the Game

```bash
python 五张牌.py
```

**Requirements:**
- Python 3.x
- pygame library: `pip install pygame`
- Chinese font support (simhei) for proper text rendering

## Architecture

This is a single-file application (`五张牌.py`) with three main classes:

### 1. Card Class (Lines 34-48)
Represents individual playing cards with:
- `value`: Card rank (3-10, J, Q, K, A, 2, 小王, 大王)
- `display`: Visual representation
- `selected`: Selection state for UI
- `draw()`: Renders card on screen

### 2. Game Class (Lines 328-520)
Handles single-player game logic (player vs AI):
- **Initialization**: Shuffles deck, deals 6 cards to player, 5 to AI
- **Turn management**: Alternates between player (0) and AI (1)
- **Card validation**: `can_play()` checks if cards can be legally played
- **AI logic**: `ai_play()` implements simple AI strategy (lines 453-504)
- **Draw mechanic**: When passing, player draws a card from deck

### 3. NetworkGame Class (Lines 50-326)
Handles multiplayer networking and game state:
- **Host/Client model**: One player creates room, other joins via IP
- **Socket communication**: TCP on port 5555, JSON message protocol
- **Turn synchronization**: `my_turn` flag controls when player can act
- **Non-blocking I/O**: Uses `setblocking(False)` for responsive gameplay

## Game Rules

### Card Values (Lines 27-32)
Cards ranked from lowest to highest:
- 3, 4, 5, 6, 7, 8, 9, 10, J, Q, K, A, 2, 小王 (Small Joker), 大王 (Big Joker)

### Valid Plays
1. **Single Card**: Any non-joker card
2. **Pair**: Two cards of same value, or one card + joker
3. **Bomb**: Three cards with at least one joker and matching non-jokers
4. **Straight**: 3+ consecutive cards (jokers can fill gaps)

### Play Rules
- First play: Any valid combination
- Following plays: Must match type and beat previous play
- Single cards: Must be exactly 1 rank higher (except 2, which beats anything below it)
- Pairs/Straights: Must be 1 rank higher with same length
- Bombs: Beat any non-bomb, or higher-ranked bombs
- **Jokers cannot be played alone**
- Passing: Draw a card, reset last play to None

## Card Validation Logic

Key validation methods (duplicated in both Game and NetworkGame):

- `is_joker()`: Checks if card is 小王 or 大王
- `is_pair()`: Validates 2-card combinations (lines 162-168, 366-372)
- `is_bomb()`: Validates 3-card bomb combinations (lines 170-181, 374-385)
- `is_straight()`: Validates consecutive sequences with joker gaps (lines 183-197, 387-401)
- `can_play()`: Master validation function (lines 199-252, 403-451)

**Important**: The validation logic has subtle differences between single-player and multiplayer modes due to how `last_play` is stored (Card objects vs strings).

## Network Protocol

JSON messages sent over TCP socket (port 5555):

### Message Types
- `{'type': 'init', 'cards': [...], 'opponent_count': N}` - Initial card deal
- `{'type': 'play', 'cards': [...], 'my_count': N}` - Player plays cards
- `{'type': 'pass'}` - Player passes turn
- `{'type': 'draw_for_opponent'}` - Request card draw for opponent
- `{'type': 'draw_card', 'card': '...'}` - Send drawn card
- `{'type': 'gameover', 'winner': '...'}` - Game end notification

### Network Flow
1. Host creates room, binds to 0.0.0.0:5555
2. Client connects to host's IP address
3. Host shuffles deck, deals cards, sends init message
4. Players alternate turns, sending play/pass messages
5. Host manages deck for card draws

## UI State Machine (Lines 536-822)

The game uses a state machine with these states:
- `menu`: Main menu with mode selection
- `waiting`: Host waiting for client to connect
- `join_input`: Client entering host IP address
- `playing`: Single-player game active
- `net_playing`: Multiplayer game active

**Controls:**
- Mouse click: Select cards, press buttons
- Space bar: Play selected cards
- R key: Restart game (single-player only)
- ESC: Return to menu

## Key Implementation Details

### Font Handling (Lines 15-25)
Attempts to load Chinese font 'simhei', falls back to default if unavailable.

### AI Strategy (Lines 453-504)
Simple greedy algorithm:
1. Try to play pairs first
2. Try straights (length 3-5)
3. Play single lowest card
4. Pass if no valid play

### Deck Management
- Deck contains 4 copies of each card value (68 cards total)
- Host manages deck in multiplayer mode
- Cards drawn when passing

### Thread Safety
Network operations use non-blocking sockets to avoid freezing the game loop. The `process_network()` method (lines 280-317) is called every frame to check for incoming messages.

## Common Modifications

When modifying this code:

1. **Adding new card types**: Update `CARD_VALUES` and `CARD_DISPLAY` dictionaries
2. **Changing game rules**: Modify validation methods in both Game and NetworkGame classes
3. **Improving AI**: Enhance `ai_play()` method with better strategy
4. **Network features**: Add new message types to protocol and handle in `process_network()`
5. **UI changes**: Modify state machine in main loop (lines 547-822)

**Note**: Card validation logic is duplicated between Game and NetworkGame classes. Changes to game rules must be applied to both classes to maintain consistency.
