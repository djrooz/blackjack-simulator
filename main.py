import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description='Blackjack Simulator')
    sub = parser.add_subparsers(dest='command')

    p_app = sub.add_parser('app', help='Launch GUI application')
    p_app.add_argument('--bankroll', type=float, default=500.0)

    p_sim = sub.add_parser('simulate', help='Run N-hand simulation')
    p_sim.add_argument('hands', type=int)
    p_sim.add_argument('--bet', type=float, default=1.0)
    p_sim.add_argument('--bankroll', type=float, default=1000.0)
    p_sim.add_argument('--no-progress', action='store_true')
    p_sim.add_argument('--graph', action='store_true')

    args = parser.parse_args()

    if args.command == 'app' or args.command is None:
        from app import main as run_app
        run_app()
    elif args.command == 'simulate':
        from simulator import run_simulation
        tracker = run_simulation(
            args.hands,
            bet=args.bet,
            bankroll=args.bankroll,
            show_progress=not args.no_progress,
        )
        tracker.print_report()
        if args.graph:
            tracker.plot_bankroll()


if __name__ == '__main__':
    main()
