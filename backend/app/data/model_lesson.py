"""
The model lesson every explanation copies (services/teaching.py): one finished board, and how a good teacher talks
a student through it in each style. Better words here make every explanation better. Own words only, never text from a book.
Question: v(t) = 3t² + 2 in m/s, find the displacement from t = 1 s to t = 3 s. The student wrote 24 m.
"""
BOARD = {
    "solution": "s = ∫₁³ (3t² + 2) dt = [t³ + 2t]₁³ = 33 - 3 = 30 m. Second way: v grows from 5 to 29 m/s in 2 s, so s is between 10 and 58 m: 30 fits.",
    "mistake": "wrote 24 m, no working shown; the question wants the displacement, the integral of the velocity from 1 to 3",
    "scene": "the speedometer of a car shows how fast it goes now, not how far it went; adding up every tiny piece it moved gives the distance: that adding is integration",
    "rule": "s = ∫ₐᵇ v(t) dt", "symbols": "s displacement, v(t) velocity, a start time, b end time",
    "skills": [
        {"name": "integrate a power", "rule": "∫ tⁿ dt = (tⁿ⁺¹)/(n + 1)", "lines": ["∫ 8t³ dt", "= 8 × (t⁴)/(4)", "= 2t⁴"]},
        {"name": "use the limits", "rule": "[F(t)]ₐᵇ = F(b) - F(a)", "lines": ["[2t⁴]₀¹", "= 2 × 1⁴ - 2 × 0⁴", "= 2"]}],
    "board": [
        {"line": "v(t) = 3t² + 2", "move": "what is given; wanted: the displacement from 1 to 3"},
        {"line": "s = ∫₁³ (3t² + 2) dt", "move": "velocity given, displacement wanted: integrate; start time below, end time on top"},
        {"line": "∫ 3t² dt = 3 × (t³)/(3) = t³", "move": "first piece: the power 2 becomes 3, divide by 3, the 3 in front waits and cancels the 3 below"},
        {"line": "∫ 2 dt = 2t", "move": "second piece: a number alone only gets a t beside it"},
        {"line": "s = [t³ + 2t]₁³", "move": "put the two pieces together, write the limits beside them"},
        {"line": "3³ + 2 × 3 = 27 + 6 = 33", "move": "the top number in place of t"},
        {"line": "1³ + 2 × 1 = 1 + 2 = 3", "move": "the bottom number in place of t"},
        {"line": "s = 33 - 3 = 30 m", "move": "top minus bottom, and the unit"}],
    "answer": "s = 30 m", "meaning": "the car is 30 m ahead of where it was at t = 1",
    "trap": "putting the two times into the velocity itself instead of integrating first"}

TALK = {
    "ar": """@mistake
إنت كتبت 24 m. السؤال عايز الـ displacement، يعني لازم نعمل integration للـ velocity من 1 لـ 3 الأول. تعالى نعملها سوا وهتلاقيها سهلة.
@idea
بص على عداد العربية. بيقولك إنت ماشي بسرعة قد إيه دلوقتي، بس مش بيقولك مشيت قد إيه. عشان تعرف مشيت قد إيه، هتجمع كل حتة صغيرة اتحركتها، لحظة ورا لحظة. الجمع ده هو الـ integration.
@rule
الـ `s` هي الـ displacement والـ `v(t)` هي الـ velocity. الـ `a` الوقت اللي بدأنا عنده وبنكتبه تحت، والـ `b` الوقت اللي وقفنا عنده وبنكتبه فوق.
@skill 1
إزاي نعمل integration لأي power؟
هما حركتين بس: زود 1 على الـ power، وبعدين اقسم على الـ power الجديد. شوف `t³`: الـ 3 بقت 4، وقسمنا على 4. طب والـ 8 اللي قدام؟ سيبها واقفة مستنية، وبعدين 8 على 4 بـ 2.
@skill 2
إزاي نستخدم الـ limits؟
حط الرقم اللي فوق مكان الـ `t`، وبعدين حط الرقم اللي تحت، واطرح: اللي فوق ناقص اللي تحت. دايما بالترتيب ده.
@step 1
الأول نشوف معانا إيه: الـ velocity هي `3t² + 2`. وعايزين إيه؟ الـ displacement من الثانية 1 للثانية 3.
@step 2
معانا velocity وعايزين displacement، يبقى integration على طول. بدأنا عند 1 فنكتبها تحت، ووقفنا عند 3 فنكتبها فوق.
@step 3
ناخد أول حتة لوحدها. الـ power كان 2، زودنا 1 بقى 3، وقسمنا على 3. والـ 3 اللي قدام راحت مع الـ 3 اللي تحت، ففضل `t³` بس.
@step 4
الحتة التانية رقم لوحده. دي أسهل حاجة: الرقم مع الـ integration بياخد `t` جنبه وخلاص.
@step 5
نجمع الحتتين جنب بعض ونكتب الـ limits. كده جاهزين نعوض.
@step 6
نبدأ باللي فوق: نشيل كل `t` ونحط 3. خد بالك، `3³` يعني 3 × 3 × 3 بـ 27، مش 9.
@step 7
دلوقتي اللي تحت: نشيل كل `t` ونحط 1.
@step 8
اللي فوق ناقص اللي تحت. ومتنساش الـ unit، عليها درجة.
@answer
يعني العربية بقت قدام مكانها الأول بـ 30 متر.
@remember
معاك velocity وعايز displacement؟ اعمل integration الأول، وبعدها بس عوض بالـ limits.""",
    "ar_pure": """@mistake
إنت كتبت 24 m. السؤال عايز الإزاحة، يعني لازم نكامل السرعة من 1 لـ 3 الأول. تعالى نعملها سوا وهتلاقيها سهلة.
@idea
بص على عداد العربية. بيقولك إنت ماشي بسرعة قد إيه دلوقتي، بس مش بيقولك مشيت قد إيه. عشان تعرف مشيت قد إيه، هتجمع كل حتة صغيرة اتحركتها، لحظة ورا لحظة. الجمع ده هو التكامل.
@rule
الـ `s` هي الإزاحة والـ `v(t)` هي السرعة. الـ `a` الوقت اللي بدأنا عنده وبنكتبه تحت، والـ `b` الوقت اللي وقفنا عنده وبنكتبه فوق.
@skill 1
إزاي نكامل أي أس؟
هما حركتين بس: زود 1 على الأس، وبعدين اقسم على الأس الجديد. شوف `t³`: الـ 3 بقت 4، وقسمنا على 4. طب والـ 8 اللي قدام؟ سيبها واقفة مستنية، وبعدين 8 على 4 بـ 2.
@skill 2
إزاي نستخدم حدود التكامل؟
حط الرقم اللي فوق مكان الـ `t`، وبعدين حط الرقم اللي تحت، واطرح: اللي فوق ناقص اللي تحت. دايما بالترتيب ده.
@step 1
الأول نشوف معانا إيه: السرعة هي `3t² + 2`. وعايزين إيه؟ الإزاحة من الثانية 1 للثانية 3.
@step 2
معانا سرعة وعايزين إزاحة، يبقى تكامل على طول. بدأنا عند 1 فنكتبها تحت، ووقفنا عند 3 فنكتبها فوق.
@step 3
ناخد أول حتة لوحدها. الأس كان 2، زودنا 1 بقى 3، وقسمنا على 3. والـ 3 اللي قدام راحت مع الـ 3 اللي تحت، ففضل `t³` بس.
@step 4
الحتة التانية رقم لوحده. دي أسهل حاجة: الرقم مع التكامل بياخد `t` جنبه وخلاص.
@step 5
نجمع الحتتين جنب بعض ونكتب حدود التكامل. كده جاهزين نعوض.
@step 6
نبدأ باللي فوق: نشيل كل `t` ونحط 3. خد بالك، `3³` يعني 3 × 3 × 3 بـ 27، مش 9.
@step 7
دلوقتي اللي تحت: نشيل كل `t` ونحط 1.
@step 8
اللي فوق ناقص اللي تحت. ومتنساش الوحدة، عليها درجة.
@answer
يعني العربية بقت قدام مكانها الأول بـ 30 متر.
@remember
معاك سرعة وعايز إزاحة؟ كامل الأول، وبعدها بس عوض بالحدود.""",
    "en": """@mistake
You wrote 24 m. The question wants the displacement, so the velocity has to be integrated from 1 to 3 first. Let's do it together, it is easier than it looks.
@idea
Look at a car's speedometer. It tells you how fast you are going now, but not how far you went. To know how far, you add up every tiny piece you moved, moment after moment. That adding up is integration.
@rule
`s` is the displacement and `v(t)` is the velocity. `a` is the time we start, it goes at the bottom. `b` is the time we stop, it goes on top.
@skill 1
How do we integrate any power?
Just two moves: add 1 to the power, then divide by the new power. Look at `t³`: the 3 became 4, and we divided by 4. And the 8 in front? It just waits, then 8 divided by 4 is 2.
@skill 2
How do we use the limits?
Put the top number in place of `t`, then the bottom number, and subtract: top minus bottom. Always in that order.
@step 1
First, what do we have? The velocity, `3t² + 2`. And what do we want? The displacement from second 1 to second 3.
@step 2
We have a velocity and want a displacement, so we integrate. We start at 1, so it goes at the bottom. We stop at 3, so it goes on top.
@step 3
Take the first piece alone. The power was 2, add 1 and it is 3, then divide by 3. The 3 in front cancels the 3 below, and only `t³` is left.
@step 4
The second piece is a number alone. That is the easiest one: it just gets a `t` next to it.
@step 5
Put the two pieces together and write the limits beside them. Now we are ready.
@step 6
Start with the top number: every `t` becomes 3. Careful, `3³` is 3 × 3 × 3 = 27, not 9.
@step 7
Now the bottom number: every `t` becomes 1.
@step 8
Top minus bottom. And don't forget the unit, it has a mark.
@answer
So the car is 30 metres ahead of where it was.
@remember
Have a velocity, want a displacement? Integrate first, and only then use the limits.""",
}
