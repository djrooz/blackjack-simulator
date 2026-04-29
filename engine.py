from dataclasses import dataclass, field
from typing import List, Callable
from cards import Card, Hand, Shoe
import rules


@dataclass
class HandResult:
    hand: Hand
    outcome: str   # 'blackjack'|'win'|'push'|'loss'|'surrender'
    net: float


@dataclass
class RoundResult:
    player_hands: List[HandResult]
    dealer_hand: Hand


class GameEngine:
    def __init__(self, shoe: Shoe):
        self.shoe = shoe

    def play_round(self, bet: float, action_fn: Callable) -> RoundResult:
        if self.shoe.needs_reshuffle:
            self.shoe.reshuffle()

        player_hand = Hand(bet=bet)
        dealer_hand = Hand()

        player_hand.add_card(self.shoe.deal())
        dealer_hand.add_card(self.shoe.deal())
        player_hand.add_card(self.shoe.deal())
        dealer_hand.add_card(self.shoe.deal())

        # Dealer peek on T or A upcard
        upcard = dealer_hand.cards[0]
        if upcard.bj_rank in ('T', 'A') and dealer_hand.is_blackjack:
            results = []
            if player_hand.is_blackjack:
                results.append(HandResult(player_hand, 'push', 0.0))
            else:
                results.append(HandResult(player_hand, 'loss', -bet))
            return RoundResult(results, dealer_hand)

        player_hands = self._resolve_player_hand(player_hand, dealer_hand, action_fn, num_hands=[1])
        self._dealer_plays(dealer_hand)
        results = [self._settle(ph, dealer_hand) for ph in player_hands]
        return RoundResult(results, dealer_hand)

    def _resolve_player_hand(self, hand: Hand, dealer_hand: Hand, action_fn: Callable, num_hands: List[int]) -> List[Hand]:
        upcard = dealer_hand.cards[0]

        if hand.is_blackjack:
            return [hand]

        while hand.can_hit:
            can_split = (hand.is_pair and num_hands[0] < rules.SPLIT_MAX_HANDS
                         and not (hand.split_from_aces and not rules.RESPLIT_ACES))
            action = action_fn(hand, upcard.bj_rank, can_split, hand.can_double, hand.can_surrender)

            if action == 'H':
                hand.add_card(self.shoe.deal())
            elif action == 'S':
                hand.stood = True
                break
            elif action == 'D':
                hand.bet *= 2
                hand.doubled = True
                hand.add_card(self.shoe.deal())
                break
            elif action == 'R':
                hand.surrendered = True
                break
            elif action == 'P':
                if not can_split:
                    action = 'H'
                    hand.add_card(self.shoe.deal())
                    continue
                num_hands[0] += 1
                split_card = hand.cards.pop()
                is_aces = hand.cards[0].rank == 'A'
                new_hand = Hand(bet=hand.bet, from_split=True, split_from_aces=is_aces)
                new_hand.add_card(split_card)
                hand.from_split = True
                hand.split_from_aces = is_aces
                hand.add_card(self.shoe.deal())
                new_hand.add_card(self.shoe.deal())
                left = self._resolve_player_hand(hand, dealer_hand, action_fn, num_hands)
                right = self._resolve_player_hand(new_hand, dealer_hand, action_fn, num_hands)
                return left + right
            else:
                hand.add_card(self.shoe.deal())

        return [hand]

    def _dealer_plays(self, hand: Hand):
        while hand.total < 17 or (hand.total == 17 and hand.is_soft and not rules.DEALER_STANDS_SOFT17):
            hand.add_card(self.shoe.deal())

    def _settle(self, player_hand: Hand, dealer_hand: Hand) -> HandResult:
        bet = player_hand.bet

        if player_hand.surrendered:
            return HandResult(player_hand, 'surrender', -bet / 2)

        if player_hand.is_blackjack:
            return HandResult(player_hand, 'blackjack', bet * rules.BLACKJACK_PAYS)

        if player_hand.is_bust:
            return HandResult(player_hand, 'loss', -bet)

        dealer_total = dealer_hand.total
        player_total = player_hand.total

        if dealer_hand.is_bust or player_total > dealer_total:
            return HandResult(player_hand, 'win', bet)
        elif player_total == dealer_total:
            return HandResult(player_hand, 'push', 0.0)
        else:
            return HandResult(player_hand, 'loss', -bet)
