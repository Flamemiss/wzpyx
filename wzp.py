import pygame
import random
import sys
import socket
import threading
import json

# 初始化
pygame.init()
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("五张牌 - 联机对战")
clock = pygame.time.Clock()

# 中文字体
try:
    font = pygame.font.SysFont('simhei', 28)
    small_font = pygame.font.SysFont('simhei', 20)
    title_font = pygame.font.SysFont('simhei', 48)
    big_font = pygame.font.SysFont('simhei', 56)
except:
    font = pygame.font.Font(None, 36)
    small_font = pygame.font.Font(None, 24)
    title_font = pygame.font.Font(None, 60)
    big_font = pygame.font.Font(None, 72)

# 牌值映射
CARD_VALUES = {'3':3, '4':4, '5':5, '6':6, '7':7, '8':8, '9':9, '10':10, 
               'J':11, 'Q':12, 'K':13, 'A':14, '2':15, '小王':16, '大王':17}
CARD_DISPLAY = {'3':'3', '4':'4', '5':'5', '6':'6', '7':'7', '8':'8', '9':'9', 
                '10':'10','J':'J', 'Q':'Q', 'K':'K', 'A':'A', '2':'2', 
                '小王':'★', '大王':'☆'}

class Card:
    def __init__(self, value):
        self.value = value
        self.display = CARD_DISPLAY[value]
        self.rect = pygame.Rect(0, 0, 80, 100)
        self.selected = False
    
    def draw(self, surface, x, y):
        self.rect.topleft = (x, y)
        color = (100, 200, 100) if self.selected else (80, 180, 80)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, (255, 255, 255), self.rect, 3, border_radius=8)
        text = font.render(self.display, True, (255, 255, 255))
        text_rect = text.get_rect(center=self.rect.center)
        surface.blit(text, text_rect)

class NetworkGame:
    def __init__(self):
        self.socket = None
        self.conn = None
        self.is_host = False
        self.connected = False
        self.my_hand = []
        self.opponent_count = 0
        self.last_play = None
        self.my_turn = False
        self.game_over = False
        self.winner = None
        self.message = ""
        self.message_time = 0
        self.deck = []
        
    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    def create_room(self, port=5555):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind(('0.0.0.0', port))
            self.socket.listen(1)
            self.is_host = True
            return True
        except Exception as e:
            self.message = f"创建失败: {e}"
            return False
    
    def wait_for_player(self):
        try:
            self.socket.settimeout(0.1)
            self.conn, addr = self.socket.accept()
            self.conn.setblocking(False)
            self.connected = True
            self.start_game()
            return True
        except socket.timeout:
            return False
        except:
            return False
    
    def join_room(self, ip, port=5555):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5)
            self.socket.connect((ip, port))
            self.socket.setblocking(False)
            self.connected = True
            self.is_host = False
            return True
        except Exception as e:
            self.message = f"连接失败: {e}"
            return False
    
    def start_game(self):
        # 主机负责发牌
        self.deck = list(CARD_VALUES.keys()) * 4
        random.shuffle(self.deck)
        
        host_cards = [self.deck.pop() for _ in range(6)]
        guest_cards = [self.deck.pop() for _ in range(5)]
        
        self.my_hand = [Card(v) for v in host_cards]
        self.sort_hand(self.my_hand)
        self.opponent_count = 5
        self.my_turn = True  # 主机先手
        
        # 发送客人的牌
        self.send_data({'type': 'init', 'cards': guest_cards, 'opponent_count': 6})
    
    def sort_hand(self, hand):
        hand.sort(key=lambda c: CARD_VALUES[c.value], reverse=True)
    
    def send_data(self, data):
        try:
            conn = self.conn if self.is_host else self.socket
            msg = json.dumps(data).encode('utf-8')
            conn.send(msg)
        except:
            pass
    
    def receive_data(self):
        try:
            conn = self.conn if self.is_host else self.socket
            data = conn.recv(4096).decode('utf-8')
            if data:
                return json.loads(data)
        except BlockingIOError:
            pass
        except:
            pass
        return None
    
    def is_joker(self, card):
        return card.value in ['小王', '大王']
    
    def count_jokers(self, cards):
        return sum(1 for c in cards if self.is_joker(c))
    
    def get_non_joker_cards(self, cards):
        return [c for c in cards if not self.is_joker(c)]
    
    def is_pair(self, cards):
        if len(cards) != 2:
            return False
        jokers = self.count_jokers(cards)
        if jokers == 2 or jokers == 1:
            return True
        return CARD_VALUES[cards[0].value] == CARD_VALUES[cards[1].value]
    
    def is_bomb(self, cards):
        if len(cards) != 3:
            return False
        jokers = self.count_jokers(cards)
        non_jokers = self.get_non_joker_cards(cards)
        if jokers == 0:
            return False
        if len(non_jokers) == 2:
            return CARD_VALUES[non_jokers[0].value] == CARD_VALUES[non_jokers[1].value]
        if jokers == 2 and len(non_jokers) == 1:
            return True
        return False
    
    def is_straight(self, cards):
        if len(cards) < 3:
            return False
        jokers = self.count_jokers(cards)
        non_jokers = self.get_non_joker_cards(cards)
        if not non_jokers:
            return False
        values = sorted([CARD_VALUES[c.value] for c in non_jokers])
        need_jokers = 0
        for i in range(len(values) - 1):
            gap = values[i + 1] - values[i] - 1
            if gap < 0:
                return False
            need_jokers += gap
        return need_jokers <= jokers
    
    def can_play(self, cards, last_play):
        if not cards:
            return False
        
        if last_play is None:
            if len(cards) == 1:
                if self.is_joker(cards[0]):
                    return False
                return True
            if self.is_pair(cards) or self.is_bomb(cards) or self.is_straight(cards):
                return True
            return False
        
        # 转换last_play为Card对象
        last_cards = [Card(v) for v in last_play] if isinstance(last_play[0], str) else last_play
        
        if self.is_bomb(cards):
            if self.is_bomb(last_cards):
                my_non = self.get_non_joker_cards(cards)
                last_non = self.get_non_joker_cards(last_cards)
                if my_non and last_non:
                    return CARD_VALUES[my_non[0].value] > CARD_VALUES[last_non[0].value]
            return True
        
        if len(cards) != len(last_cards):
            return False
        
        if len(cards) == 1:
            if self.is_joker(cards[0]):
                return False
            card_val = CARD_VALUES[cards[0].value]
            last_val = CARD_VALUES[last_cards[0].value]
            if card_val == 15:
                return last_val < 15
            return card_val == last_val + 1
        
        if len(cards) == 2 and self.is_pair(cards) and self.is_pair(last_cards):
            my_non = self.get_non_joker_cards(cards)
            last_non = self.get_non_joker_cards(last_cards)
            if my_non and last_non:
                return CARD_VALUES[my_non[0].value] == CARD_VALUES[last_non[0].value] + 1
            elif my_non:
                return True
            return False
        
        if self.is_straight(cards) and self.is_straight(last_cards):
            my_non = self.get_non_joker_cards(cards)
            last_non = self.get_non_joker_cards(last_cards)
            if my_non and last_non:
                my_min = min(CARD_VALUES[c.value] for c in my_non)
                last_min = min(CARD_VALUES[c.value] for c in last_non)
                return my_min == last_min + 1
        
        return False
    
    def play_cards(self, cards):
        card_values = [c.value for c in cards]
        for card in cards:
            self.my_hand.remove(card)
        self.last_play = card_values
        self.my_turn = False
        
        self.send_data({
            'type': 'play',
            'cards': card_values,
            'my_count': len(self.my_hand)
        })
        
        if not self.my_hand:
            self.game_over = True
            self.winner = "你赢了！"
            self.send_data({'type': 'gameover', 'winner': 'opponent'})
    
    def pass_turn(self):
        self.my_turn = False
        self.send_data({'type': 'pass'})
        # 抓一张牌
        if self.deck:
            new_card = Card(self.deck.pop())
            self.send_data({'type': 'draw_for_opponent'})
    
    def process_network(self):
        data = self.receive_data()
        if data:
            if data['type'] == 'init':
                self.my_hand = [Card(v) for v in data['cards']]
                self.sort_hand(self.my_hand)
                self.opponent_count = data['opponent_count']
                self.my_turn = False
            elif data['type'] == 'play':
                self.last_play = data['cards']
                self.opponent_count = data['my_count']
                self.my_turn = True
                self.message = "对方出牌了"
                self.message_time = pygame.time.get_ticks()
                if self.opponent_count == 0:
                    self.game_over = True
                    self.winner = "对方赢了"
            elif data['type'] == 'pass':
                self.last_play = None
                self.my_turn = True
                self.message = "对方要不起"
                self.message_time = pygame.time.get_ticks()
                # 我抓一张牌
                if self.is_host and self.deck:
                    new_card = Card(self.deck.pop())
                    self.my_hand.append(new_card)
                    self.sort_hand(self.my_hand)
            elif data['type'] == 'draw_for_opponent':
                if self.is_host and self.deck:
                    card_value = self.deck.pop()
                    self.send_data({'type': 'draw_card', 'card': card_value})
            elif data['type'] == 'draw_card':
                new_card = Card(data['card'])
                self.my_hand.append(new_card)
                self.sort_hand(self.my_hand)
            elif data['type'] == 'gameover':
                self.game_over = True
                self.winner = "你赢了！"
    
    def close(self):
        try:
            if self.conn:
                self.conn.close()
            if self.socket:
                self.socket.close()
        except:
            pass

class Game:
    def __init__(self, mode='ai'):
        self.mode = mode
        self.deck = list(CARD_VALUES.keys()) * 4
        random.shuffle(self.deck)
        
        self.player_hand = [Card(self.deck.pop()) for _ in range(6)]
        self.ai_hand = [Card(self.deck.pop()) for _ in range(5)]
        
        self.sort_hand(self.player_hand)
        self.sort_hand(self.ai_hand)
        
        self.last_play = None
        self.current_player = 0
        self.game_over = False
        self.winner = None
        self.ai_pass_msg = None
        self.ai_pass_time = 0
        self.player_pass_msg = None
        self.player_pass_time = 0
        
    def sort_hand(self, hand):
        hand.sort(key=lambda c: CARD_VALUES[c.value], reverse=True)
    
    def draw_card(self, hand):
        if self.deck:
            hand.append(Card(self.deck.pop()))
            self.sort_hand(hand)
    
    def is_joker(self, card):
        return card.value in ['小王', '大王']
    
    def count_jokers(self, cards):
        return sum(1 for c in cards if self.is_joker(c))
    
    def get_non_joker_cards(self, cards):
        return [c for c in cards if not self.is_joker(c)]
    
    def is_pair(self, cards):
        if len(cards) != 2:
            return False
        jokers = self.count_jokers(cards)
        if jokers == 2 or jokers == 1:
            return True
        return CARD_VALUES[cards[0].value] == CARD_VALUES[cards[1].value]
    
    def is_bomb(self, cards):
        if len(cards) != 3:
            return False
        jokers = self.count_jokers(cards)
        non_jokers = self.get_non_joker_cards(cards)
        if jokers == 0:
            return False
        if len(non_jokers) == 2:
            return CARD_VALUES[non_jokers[0].value] == CARD_VALUES[non_jokers[1].value]
        if jokers == 2 and len(non_jokers) == 1:
            return True
        return False
    
    def is_straight(self, cards):
        if len(cards) < 3:
            return False
        jokers = self.count_jokers(cards)
        non_jokers = self.get_non_joker_cards(cards)
        if not non_jokers:
            return False
        values = sorted([CARD_VALUES[c.value] for c in non_jokers])
        need_jokers = 0
        for i in range(len(values) - 1):
            gap = values[i + 1] - values[i] - 1
            if gap < 0:
                return False
            need_jokers += gap
        return need_jokers <= jokers
    
    def can_play(self, cards, last_play):
        if not cards:
            return False
        if last_play is None:
            if len(cards) == 1:
                if self.is_joker(cards[0]):
                    return False
                return True
            if self.is_pair(cards) or self.is_bomb(cards) or self.is_straight(cards):
                return True
            return False
        
        if self.is_bomb(cards):
            if self.is_bomb(last_play):
                my_non = self.get_non_joker_cards(cards)
                last_non = self.get_non_joker_cards(last_play)
                if my_non and last_non:
                    return CARD_VALUES[my_non[0].value] > CARD_VALUES[last_non[0].value]
            return True
        
        if len(cards) != len(last_play):
            return False
        
        if len(cards) == 1:
            if self.is_joker(cards[0]):
                return False
            card_val = CARD_VALUES[cards[0].value]
            last_val = CARD_VALUES[last_play[0].value]
            if card_val == 15:
                return last_val < 15
            return card_val == last_val + 1
        
        if len(cards) == 2 and self.is_pair(cards) and self.is_pair(last_play):
            my_non = self.get_non_joker_cards(cards)
            last_non = self.get_non_joker_cards(last_play)
            if my_non and last_non:
                return CARD_VALUES[my_non[0].value] == CARD_VALUES[last_non[0].value] + 1
            elif my_non:
                return True
            return False
        
        if self.is_straight(cards) and self.is_straight(last_play):
            my_non = self.get_non_joker_cards(cards)
            last_non = self.get_non_joker_cards(last_play)
            if my_non and last_non:
                my_min = min(CARD_VALUES[c.value] for c in my_non)
                last_min = min(CARD_VALUES[c.value] for c in last_non)
                return my_min == last_min + 1
        return False
    
    def ai_play(self):
        if self.last_play and len(self.last_play) >= 3:
            need_len = len(self.last_play)
            sorted_hand = sorted(self.ai_hand, key=lambda c: CARD_VALUES[c.value])
            for i in range(len(sorted_hand) - need_len + 1):
                combo = sorted_hand[i:i+need_len]
                if self.can_play(combo, self.last_play):
                    self.play_cards(combo)
                    return
        elif self.last_play and len(self.last_play) == 2:
            value_count = {}
            for card in self.ai_hand:
                if not self.is_joker(card):
                    value_count[card.value] = value_count.get(card.value, []) + [card]
            for value, cards_list in value_count.items():
                if len(cards_list) >= 2:
                    pair = cards_list[:2]
                    if self.can_play(pair, self.last_play):
                        self.play_cards(pair)
                        return
        elif self.last_play is None or len(self.last_play) == 1:
            value_count = {}
            for card in self.ai_hand:
                if not self.is_joker(card):
                    value_count[card.value] = value_count.get(card.value, []) + [card]
            for value, cards_list in value_count.items():
                if len(cards_list) >= 2:
                    pair = cards_list[:2]
                    if self.can_play(pair, self.last_play):
                        self.play_cards(pair)
                        return
            
            sorted_hand = sorted([c for c in self.ai_hand if not self.is_joker(c)], 
                                key=lambda c: CARD_VALUES[c.value])
            for length in [3, 4, 5]:
                if len(sorted_hand) >= length:
                    for i in range(len(sorted_hand) - length + 1):
                        combo = sorted_hand[i:i+length]
                        if self.can_play(combo, self.last_play):
                            self.play_cards(combo)
                            return
            
            for card in self.ai_hand:
                if not self.is_joker(card) and self.can_play([card], self.last_play):
                    self.play_cards([card])
                    return
        
        self.ai_pass_msg = "电脑: 要不起!"
        self.ai_pass_time = pygame.time.get_ticks()
        self.draw_card(self.player_hand)
        self.last_play = None
        self.current_player = 0
    
    def play_cards(self, cards):
        for card in cards:
            if self.current_player == 0:
                self.player_hand.remove(card)
            else:
                self.ai_hand.remove(card)
        self.last_play = cards
        self.current_player = 1 - self.current_player
        
        if not self.player_hand:
            self.game_over = True
            self.winner = "你赢了！"
        elif not self.ai_hand:
            self.game_over = True
            self.winner = "电脑赢了"

def draw_button(surface, rect, text, color=(80, 180, 80)):
    pygame.draw.rect(surface, color, rect, border_radius=12)
    pygame.draw.rect(surface, (255, 255, 255), rect, 3, border_radius=12)
    text_surf = font.render(text, True, (255, 255, 255))
    text_rect = text_surf.get_rect(center=rect.center)
    surface.blit(text_surf, text_rect)

def main():
    game = None
    net_game = None
    selected_cards = []
    pass_button = pygame.Rect(650, 420, 100, 40)
    
    # 菜单状态
    state = 'menu'  # menu, waiting, join_input, playing, net_playing
    ip_input = ""
    
    # 按钮
    ai_btn = pygame.Rect(250, 200, 300, 60)
    create_btn = pygame.Rect(250, 280, 300, 60)
    join_btn = pygame.Rect(250, 360, 300, 60)
    back_btn = pygame.Rect(20, 20, 100, 40)
    confirm_btn = pygame.Rect(300, 350, 200, 50)
    
    running = True
    while running:
        screen.fill((20, 40, 20))
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                mouse_pos = pygame.mouse.get_pos()
                
                if state == 'menu':
                    if ai_btn.collidepoint(mouse_pos):
                        game = Game(mode='ai')
                        selected_cards = []
                        state = 'playing'
                    elif create_btn.collidepoint(mouse_pos):
                        net_game = NetworkGame()
                        if net_game.create_room():
                            state = 'waiting'
                    elif join_btn.collidepoint(mouse_pos):
                        ip_input = ""
                        state = 'join_input'
                
                elif state == 'waiting':
                    if back_btn.collidepoint(mouse_pos):
                        if net_game:
                            net_game.close()
                            net_game = None
                        state = 'menu'
                
                elif state == 'join_input':
                    if back_btn.collidepoint(mouse_pos):
                        state = 'menu'
                    elif confirm_btn.collidepoint(mouse_pos) and ip_input:
                        net_game = NetworkGame()
                        if net_game.join_room(ip_input):
                            state = 'net_playing'
                        else:
                            state = 'menu'
                
                elif state == 'playing' and game and not game.game_over:
                    if game.current_player == 0:
                        if pass_button.collidepoint(mouse_pos) and game.last_play:
                            game.player_pass_msg = "你: 要不起!"
                            game.player_pass_time = pygame.time.get_ticks()
                            game.draw_card(game.ai_hand)
                            game.last_play = None
                            game.current_player = 1
                            for c in selected_cards:
                                c.selected = False
                            selected_cards = []
                        else:
                            for card in game.player_hand:
                                if card.rect.collidepoint(mouse_pos):
                                    if card in selected_cards:
                                        selected_cards.remove(card)
                                        card.selected = False
                                    else:
                                        selected_cards.append(card)
                                        card.selected = True
                
                elif state == 'net_playing' and net_game and not net_game.game_over:
                    if net_game.my_turn:
                        if pass_button.collidepoint(mouse_pos) and net_game.last_play:
                            net_game.pass_turn()
                            for c in selected_cards:
                                c.selected = False
                            selected_cards = []
                        else:
                            for card in net_game.my_hand:
                                if card.rect.collidepoint(mouse_pos):
                                    if card in selected_cards:
                                        selected_cards.remove(card)
                                        card.selected = False
                                    else:
                                        selected_cards.append(card)
                                        card.selected = True
            
            if event.type == pygame.KEYDOWN:
                if state == 'join_input':
                    if event.key == pygame.K_BACKSPACE:
                        ip_input = ip_input[:-1]
                    elif event.key == pygame.K_RETURN and ip_input:
                        net_game = NetworkGame()
                        if net_game.join_room(ip_input):
                            state = 'net_playing'
                        else:
                            state = 'menu'
                    elif event.unicode in '0123456789.':
                        ip_input += event.unicode
                
                elif state in ['playing', 'net_playing']:
                    if event.key == pygame.K_ESCAPE:
                        if net_game:
                            net_game.close()
                            net_game = None
                        game = None
                        selected_cards = []
                        state = 'menu'
        
        # 状态处理
        if state == 'menu':
            title = title_font.render("五张牌", True, (255, 215, 0))
            screen.blit(title, title.get_rect(center=(400, 100)))
            subtitle = font.render("联机对战版", True, (200, 200, 200))
            screen.blit(subtitle, subtitle.get_rect(center=(400, 150)))
            
            draw_button(screen, ai_btn, "单人模式 (对战电脑)")
            draw_button(screen, create_btn, "创建房间 (邀请好友)", (80, 120, 180))
            draw_button(screen, join_btn, "加入房间 (输入IP)", (180, 120, 80))
            
            hint = small_font.render("好友模式：创建房间后分享IP地址给好友", True, (150, 150, 150))
            screen.blit(hint, hint.get_rect(center=(400, 480)))
        
        elif state == 'waiting':
            if net_game and net_game.wait_for_player():
                state = 'net_playing'
            
            title = title_font.render("等待好友加入...", True, (255, 215, 0))
            screen.blit(title, title.get_rect(center=(400, 200)))
            
            ip = net_game.get_local_ip() if net_game else ""
            ip_text = font.render(f"你的IP地址: {ip}", True, (100, 255, 100))
            screen.blit(ip_text, ip_text.get_rect(center=(400, 280)))
            
            hint = font.render("把IP地址发给好友，让TA加入房间", True, (200, 200, 200))
            screen.blit(hint, hint.get_rect(center=(400, 340)))
            
            draw_button(screen, back_btn, "返回", (180, 80, 80))
        
        elif state == 'join_input':
            title = title_font.render("输入好友的IP地址", True, (255, 215, 0))
            screen.blit(title, title.get_rect(center=(400, 180)))
            
            input_box = pygame.Rect(200, 270, 400, 50)
            pygame.draw.rect(screen, (60, 60, 60), input_box, border_radius=8)
            pygame.draw.rect(screen, (255, 255, 255), input_box, 2, border_radius=8)
            ip_surf = font.render(ip_input + "|", True, (255, 255, 255))
            screen.blit(ip_surf, (input_box.x + 15, input_box.y + 12))
            
            draw_button(screen, confirm_btn, "连接", (80, 180, 80))
            draw_button(screen, back_btn, "返回", (180, 80, 80))
        
        elif state == 'playing' and game:
            # 空格出牌
            keys = pygame.key.get_pressed()
            if game.current_player == 0 and not game.game_over:
                if keys[pygame.K_SPACE] and selected_cards:
                    if game.can_play(selected_cards, game.last_play):
                        game.play_cards(selected_cards)
                        for c in selected_cards:
                            c.selected = False
                        selected_cards = []
                    else:
                        for c in selected_cards:
                            c.selected = False
                        selected_cards = []
            
            # AI出牌
            if game.current_player == 1 and not game.game_over:
                pygame.time.delay(500)
                game.ai_play()
            
            # 绘制对方手牌（背面）
            for i in range(min(5, len(game.ai_hand))):
                pygame.draw.rect(screen, (60, 60, 60), (50 + i*90, 50, 80, 100), border_radius=8)
                pygame.draw.rect(screen, (100, 100, 100), (50 + i*90, 50, 80, 100), 2, border_radius=8)
            
            # 绘制我的手牌
            for i, card in enumerate(game.player_hand):
                card.draw(screen, 50 + i*90, 420)
            
            for card in selected_cards:
                pygame.draw.rect(screen, (255, 255, 0), card.rect, 5, border_radius=8)
            
            if game.last_play:
                for i, card in enumerate(game.last_play):
                    card.draw(screen, 250 + i*90, 250)
            
            turn_text = "你的回合 - 空格出牌" if game.current_player == 0 else "电脑思考中..."
            screen.blit(font.render(turn_text, True, (255, 255, 255)), (20, 200))
            
            if game.current_player == 0 and game.last_play and not game.game_over:
                draw_button(screen, pass_button, "要不起", (180, 80, 80))
            
            if game.ai_pass_msg and pygame.time.get_ticks() - game.ai_pass_time < 2000:
                screen.blit(font.render(game.ai_pass_msg, True, (255, 100, 100)), (300, 150))
            if game.player_pass_msg and pygame.time.get_ticks() - game.player_pass_time < 2000:
                screen.blit(font.render(game.player_pass_msg, True, (255, 200, 100)), (300, 350))
            
            screen.blit(font.render(f"你:{len(game.player_hand)} 电脑:{len(game.ai_hand)}", True, (255, 255, 255)), (20, 250))
            screen.blit(small_font.render("ESC: 返回菜单", True, (150, 150, 150)), (650, 10))
            
            if game.game_over:
                overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
                overlay.set_alpha(180)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, 0))
                
                box_rect = pygame.Rect(150, 150, 500, 300)
                pygame.draw.rect(screen, (40, 80, 40), box_rect, border_radius=20)
                pygame.draw.rect(screen, (255, 215, 0), box_rect, 5, border_radius=20)
                
                color = (255, 215, 0) if "你赢" in game.winner else (255, 100, 100)
                title = big_font.render(game.winner, True, color)
                screen.blit(title, title.get_rect(center=(400, 250)))
                
                screen.blit(font.render("按 R 重新开始  ESC 返回菜单", True, (100, 255, 100)), 
                           font.render("按 R 重新开始  ESC 返回菜单", True, (100, 255, 100)).get_rect(center=(400, 350)))
                
                if keys[pygame.K_r]:
                    game = Game(mode='ai')
                    selected_cards = []
        
        elif state == 'net_playing' and net_game:
            net_game.process_network()
            
            keys = pygame.key.get_pressed()
            if net_game.my_turn and not net_game.game_over:
                if keys[pygame.K_SPACE] and selected_cards:
                    if net_game.can_play(selected_cards, net_game.last_play):
                        net_game.play_cards(selected_cards)
                        for c in selected_cards:
                            c.selected = False
                        selected_cards = []
                    else:
                        for c in selected_cards:
                            c.selected = False
                        selected_cards = []
            
            # 绘制对方手牌（背面）
            for i in range(min(5, net_game.opponent_count)):
                pygame.draw.rect(screen, (60, 60, 60), (50 + i*90, 50, 80, 100), border_radius=8)
                pygame.draw.rect(screen, (100, 100, 100), (50 + i*90, 50, 80, 100), 2, border_radius=8)
            
            # 绘制我的手牌
            for i, card in enumerate(net_game.my_hand):
                card.draw(screen, 50 + i*90, 420)
            
            for card in selected_cards:
                pygame.draw.rect(screen, (255, 255, 0), card.rect, 5, border_radius=8)
            
            if net_game.last_play:
                last_cards = [Card(v) for v in net_game.last_play]
                for i, card in enumerate(last_cards):
                    card.draw(screen, 250 + i*90, 250)
            
            turn_text = "你的回合 - 空格出牌" if net_game.my_turn else "等待对方出牌..."
            screen.blit(font.render(turn_text, True, (255, 255, 255)), (20, 200))
            
            if net_game.my_turn and net_game.last_play and not net_game.game_over:
                draw_button(screen, pass_button, "要不起", (180, 80, 80))
            
            if net_game.message and pygame.time.get_ticks() - net_game.message_time < 2000:
                screen.blit(font.render(net_game.message, True, (255, 200, 100)), (300, 150))
            
            screen.blit(font.render(f"你:{len(net_game.my_hand)} 对方:{net_game.opponent_count}", True, (255, 255, 255)), (20, 250))
            screen.blit(small_font.render("ESC: 返回菜单", True, (150, 150, 150)), (650, 10))
            
            if net_game.game_over:
                overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
                overlay.set_alpha(180)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, 0))
                
                box_rect = pygame.Rect(150, 150, 500, 300)
                pygame.draw.rect(screen, (40, 80, 40), box_rect, border_radius=20)
                pygame.draw.rect(screen, (255, 215, 0), box_rect, 5, border_radius=20)
                
                color = (255, 215, 0) if "你赢" in net_game.winner else (255, 100, 100)
                title = big_font.render(net_game.winner, True, color)
                screen.blit(title, title.get_rect(center=(400, 250)))
                
                screen.blit(font.render("ESC 返回菜单", True, (100, 255, 100)), 
                           font.render("ESC 返回菜单", True, (100, 255, 100)).get_rect(center=(400, 350)))
        
        pygame.display.flip()
        clock.tick(60)
    
    if net_game:
        net_game.close()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
