import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'features/auth/otp_screen.dart';
import 'features/auth/phone_screen.dart';
import 'features/bills/bill_history_screen.dart';
import 'features/bills/bill_pay_screen.dart';
import 'features/bills/bill_wait_screen.dart';
import 'features/deals/deal_payment_wait_screen.dart';
import 'features/deals/deal_screen.dart';
import 'features/deals/my_home_screen.dart';
import 'features/deposits/deposits_screen.dart';
import 'features/favourites/favourites_screen.dart';
import 'features/landlord_request/my_requests_screen.dart';
import 'features/landlord_request/request_screen.dart';
import 'features/listings/detail_screen.dart';
import 'features/listings/feed_screen.dart';
import 'features/scout/assignment_screen.dart';
import 'features/scout/assignments_screen.dart';
import 'features/scout/capture_screen.dart';
import 'features/scout/checklist_screen.dart';
import 'features/scout/earnings_screen.dart';
import 'features/scout/scout_providers.dart';
import 'features/scout/slip_capture_screen.dart';
import 'features/rent/rent_payment_wait_screen.dart';
import 'features/moving/move_detail_screen.dart';
import 'features/moving/move_request_screen.dart';
import 'features/moving/moves_screen.dart';
import 'features/services/services_screen.dart';
import 'features/settings/settings_screen.dart';
import 'features/signs/sign_screen.dart';
import 'features/viewings/my_viewings_screen.dart';
import 'features/viewings/payment_wait_screen.dart';
import 'features/viewings/slot_picker_screen.dart';
import 'features/viewings/viewing_detail_screen.dart';
import 'l10n/app_localizations.dart';

final _rootNavigatorKey = GlobalKey<NavigatorState>();

/// Shell branch indexes; the Scout branch is always there but only reachable by scouts (R12).
const _feedBranch = 0, _favouritesBranch = 1, _scoutBranch = 2, _settingsBranch = 3;

int _id(GoRouterState state) => int.parse(state.pathParameters['id']!);

final routerProvider = Provider<GoRouter>((ref) {
  final isScout = ValueNotifier<bool>(ref.read(isScoutProvider));
  ref.listen<bool>(isScoutProvider, (_, next) => isScout.value = next);
  ref.onDispose(isScout.dispose);

  return GoRouter(
    navigatorKey: _rootNavigatorKey,
    initialLocation: '/',
    refreshListenable: isScout,
    redirect: (_, state) =>
        state.matchedLocation.startsWith('/scout') && !isScout.value ? '/' : null,
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => _HomeShell(shell: shell),
        branches: [
          StatefulShellBranch(routes: [
            GoRoute(path: '/', builder: (_, _) => const FeedScreen()),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(path: '/favourites', builder: (_, _) => const FavouritesScreen()),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/scout',
              builder: (_, _) => const AssignmentsScreen(),
              routes: [
                // Before ':id' so "earnings" isn't parsed as an assignment id.
                GoRoute(path: 'earnings', builder: (_, _) => const EarningsScreen()),
                GoRoute(
                  path: ':id',
                  builder: (_, state) => AssignmentScreen(assignmentId: _id(state)),
                  routes: [
                    GoRoute(
                      path: 'capture',
                      parentNavigatorKey: _rootNavigatorKey,
                      builder: (_, state) => CaptureScreen(assignmentId: _id(state)),
                    ),
                    GoRoute(
                      path: 'checklist',
                      parentNavigatorKey: _rootNavigatorKey,
                      builder: (_, state) => ChecklistScreen(assignmentId: _id(state)),
                    ),
                    GoRoute(
                      path: 'slip',
                      parentNavigatorKey: _rootNavigatorKey,
                      builder: (_, state) => SlipCaptureScreen(assignmentId: _id(state)),
                    ),
                  ],
                ),
              ],
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
          ]),
        ],
      ),
      GoRoute(
        path: '/listing/:id',
        builder: (_, state) =>
            ListingDetailScreen(listingId: int.parse(state.pathParameters['id']!)),
      ),
      GoRoute(path: '/listing/:id/book', builder: (_, state) => SlotPickerScreen(listingId: _id(state))),
      GoRoute(path: '/my-viewings', builder: (_, _) => const MyViewingsScreen()),
      GoRoute(path: '/viewing/:id', builder: (_, state) => ViewingDetailScreen(viewingId: _id(state))),
      GoRoute(path: '/viewing/:id/pay', builder: (_, state) => PaymentWaitScreen(viewingId: _id(state))),
      GoRoute(path: '/deposits', builder: (_, _) => const DepositsScreen()),
      GoRoute(path: '/deal/:id', builder: (_, state) => DealScreen(dealId: _id(state))),
      GoRoute(path: '/deal/:id/pay', builder: (_, state) => DealPaymentWaitScreen(dealId: _id(state))),
      GoRoute(path: '/my-home', builder: (_, _) => const MyHomeScreen()),
      GoRoute(
        path: '/rent/pay/:paymentId',
        builder: (_, state) =>
            RentPaymentWaitScreen(paymentId: int.parse(state.pathParameters['paymentId']!)),
      ),
      GoRoute(
        path: '/services',
        builder: (_, _) => const ServicesScreen(),
        routes: [
          GoRoute(
            path: 'bills',
            builder: (_, _) => const BillPayScreen(),
            routes: [
              GoRoute(path: 'history', builder: (_, _) => const BillHistoryScreen()),
              GoRoute(path: ':id', builder: (_, state) => BillWaitScreen(purchaseId: _id(state))),
            ],
          ),
          GoRoute(
            path: 'moves',
            builder: (_, _) => const MovesScreen(),
            routes: [
              GoRoute(path: 'new', builder: (_, _) => const MoveRequestScreen()),
              GoRoute(path: ':id', builder: (_, state) => MoveDetailScreen(moveId: _id(state))),
            ],
          ),
        ],
      ),
      // Gate sign links (App Links open the app here, also on a cold start).
      GoRoute(path: '/s/:code', builder: (_, state) => SignScreen(code: state.pathParameters['code']!)),
      GoRoute(path: '/landlord-request', builder: (_, _) => const RequestScreen()),
      GoRoute(path: '/my-requests', builder: (_, _) => const MyRequestsScreen()),
      GoRoute(path: '/login', builder: (_, _) => const PhoneScreen()),
      GoRoute(
        path: '/login/otp',
        builder: (_, state) => OtpScreen(
          phone: state.uri.queryParameters['phone'] ?? '',
          resendIn: int.tryParse(state.uri.queryParameters['resend'] ?? '') ?? 60,
        ),
      ),
    ],
  );
});

class _HomeShell extends ConsumerWidget {
  const _HomeShell({required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final scout = ref.watch(isScoutProvider);
    // Visible destinations → branch indexes (the Scout tab only for scouts).
    final branches = [_feedBranch, _favouritesBranch, if (scout) _scoutBranch, _settingsBranch];
    final selected = branches.indexOf(shell.currentIndex);
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: selected < 0 ? 0 : selected,
        onDestinationSelected: (i) {
          final branch = branches[i];
          // Branch screens stay alive, so the Scout screen's initState runs only once: coming
          // back to the tab (say, after the connection returns) refreshes and retries uploads.
          if (branch == _scoutBranch && shell.currentIndex != _scoutBranch) {
            ref.read(assignmentsProvider.notifier).sync();
          }
          shell.goBranch(branch, initialLocation: branch == shell.currentIndex);
        },
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), label: t.navFeed),
          NavigationDestination(icon: const Icon(Icons.favorite_border), label: t.navFavourites),
          if (scout)
            NavigationDestination(
              key: const ValueKey('nav-scout'),
              icon: const Icon(Icons.assignment_ind_outlined),
              label: t.navScout,
            ),
          NavigationDestination(icon: const Icon(Icons.settings_outlined), label: t.navSettings),
        ],
      ),
    );
  }
}
