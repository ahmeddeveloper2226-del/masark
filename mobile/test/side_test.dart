// One sign-in, two sides: which account the app asks the server for, and that their saved data never mixes.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:masark/core/api/offline_store.dart';
import 'package:masark/core/l10n/strings.dart';
import 'package:masark/features/auth/auth_screen.dart';
import 'package:masark/state/providers.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  for (final lang in ['ar', 'en']) {
    testWidgets('choosing parent on the sign-in page is remembered ($lang)', (tester) async {
      tester.view.physicalSize = const Size(360, 900);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final box = ProviderContainer(overrides: [sharedPrefsProvider.overrideWithValue(prefs), stringsProvider.overrideWithValue(S(lang))]);
      addTearDown(box.dispose);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: box,
        child: MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(size: Size(360, 900), disableAnimations: true),
            child: Directionality(
                textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr, child: AuthScreen(onBackToOpening: () {})),
          ),
        ),
      ));
      await tester.pump(const Duration(seconds: 1));
      expect(box.read(parentSideProvider), isFalse);
      await tester.ensureVisible(find.text(S(lang)('fam.im_parent')));
      await tester.tap(find.text(S(lang)('fam.im_parent')));
      await tester.pump(const Duration(milliseconds: 300));
      expect(box.read(parentSideProvider), isTrue);
      expect(prefs.getBool('parent_side'), isTrue); // also after the app is closed
      expect(tester.takeException(), isNull);
    });
  }

  test('the two sides keep their saved answers apart', () async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    var account = 'u';
    final store = OfflineStore(prefs, () => account)..save('/users/me', {'name': 'student'});
    account = 'u~staff';
    expect(store.has('/users/me'), isFalse);
  });
}
