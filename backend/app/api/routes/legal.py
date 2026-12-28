"""
Public pages the app stores require (no login):

  GET /privacy          privacy policy (Arabic + English)       -> Google Play + App Store "Privacy policy URL"
  GET /delete-account   how to delete the account and its data  -> Google Play "Delete account URL"

The contact address comes from SUPPORT_EMAIL in .env (set it before publishing).
"""
from html import escape

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.core.config import get_settings

router = APIRouter(tags=["legal"], include_in_schema=False)

_STYLE = """
<style>
  :root { color-scheme: light dark; --ink:#0f2a2e; --muted:#4b6366; --accent:#0d9488; --bg:#f5fbfa; --card:#fff; }
  @media (prefers-color-scheme: dark) { :root { --ink:#e6f4f2; --muted:#a3bcbb; --accent:#2dd4bf; --bg:#08161a; --card:#0e2226; } }
  body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.75 system-ui, "Segoe UI", Tahoma, sans-serif; }
  main { max-width:760px; margin:0 auto; padding:24px 16px 64px; }
  section { background:var(--card); border-radius:18px; padding:20px 22px; margin:18px 0; }
  h1 { color:var(--accent); font-size:1.7rem; margin:.2em 0; } h2 { font-size:1.15rem; margin:1.2em 0 .3em; }
  p, li { color:var(--muted); } a { color:var(--accent); } .en { direction:ltr; text-align:left; }
  .ar { direction:rtl; text-align:right; } small { color:var(--muted); }
</style>
"""


def _contact() -> str:
    email = get_settings().SUPPORT_EMAIL.strip()
    return f'<a href="mailto:{escape(email)}">{escape(email)}</a>' if email else "(SUPPORT_EMAIL not set)"


def _page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        f'<!doctype html><html lang="ar"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>{_STYLE}</head>'
        f"<body><main>{body}</main></body></html>"
    )


@router.get("/privacy", response_class=HTMLResponse)
def privacy() -> HTMLResponse:
    c = _contact()
    return _page("Masark · Privacy policy", f"""
<section class="ar">
  <h1>سياسة الخصوصية — مسارك</h1>
  <p>مسارك تطبيق لتنظيم المذاكرة لطلاب المرحلتين الإعدادية والثانوية. الصفحة دي بتوضح إيه البيانات اللي بنجمعها وليه.</p>
  <h2>البيانات اللي بنجمعها</h2>
  <ul>
    <li><b>الحساب:</b> الاسم، البريد الإلكتروني، والصورة لو سجّلت بجوجل أو أبل.</li>
    <li><b>الملف الدراسي:</b> المرحلة والسنة، أوقات المذاكرة، ورقم الموبايل لو كتبته (اختياري).</li>
    <li><b>المذاكرة:</b> المواد والمحاضرات وتقدّمك فيها، الخطة، ملاحظاتك، شرحك للمحاضرات وإجاباتك في الاختبارات والمراجعات، وصور الامتحانات والواجبات المتصححة اللي بتضيفها (بتتبعت لـ Groq عشان تتقري)، ونقاطك.</li>
    <li><b>المجتمع:</b> الملخصات والشروحات والصور وملفات PDF والتعليقات اللي بتنشرها، وتصويتك وبلاغاتك.</li>
    <li><b>الجهاز:</b> رمز التنبيهات (عشان نبعتلك تذكير المذاكرة).</li>
    <li><b>طلب انضمام مدرسة:</b> لو سجّلت مدرستك: اسم المدرسة والمدينة، واسمك ووظيفتك وتليفونك، علشان نكلمك ونتأكد. الطلب المرفوض بيتمسح بعد 30 يوم، واللي متردش عليه بعد 90 يوم.</li>
  </ul>
  <h2>بنستخدمها في إيه</h2>
  <p>بس عشان التطبيق يشتغل: تنظيم مذاكرتك، الخطة، التذكيرات، المراجعة، المساعد الذكي، المجتمع ولوحة المتصدرين.
  <b>مش بنبيع بياناتك، ومفيش إعلانات ولا تتبّع.</b></p>
  <h2>مين بيشوف بياناتك</h2>
  <ul>
    <li>منشوراتك في المجتمع وتعليقاتك بتظهر لطلاب نفس سنتك باسمك الأول وأول حرف من اسم العيلة. نفس الاسم بيظهر في لوحة المتصدرين، وتقدر تخفي نفسك منها.</li>
    <li>ولي أمرك أو مدرسك، <b>بس لو إنت اديته كود من التطبيق</b>: بيشوف اللي اخترته (تقدمك، نتايجك ونقط ضعفك، خطة الأسبوع)، والمدرس بيشوف كمان إجاباتك في الاختبارات. ملاحظاتك ومحادثات المساعد ونشاطك في المجتمع ورقمك وإيميلك مش بيتشاركوا. صور الامتحانات والواجبات اللي بتضيفها بيشوفها المدرس اللي اديته صلاحية النتايج بس، مش ولي الأمر. ولي الأمر بيوصله كمان، <b>من اللي اخترت تشاركه بس</b>، تقرير كل أسبوع وكل شهر، وإشعار لو واجب فات أو مستواك اتغير كتير. من <b>حسابي ← مين يشوف بياناتي</b> تقدر تعرف مين شاف إيه وتوقف أي حد في أي وقت.</li>
    <li>مدرس فصلك، <b>بس لو إنت انضميت لفصله بكود المدرس</b>: بيشوف اسمك، وفي <b>مادته بس</b> تقدمك ونتايجك وإجاباتك وصور ورقك المتصحح وصور حلولك اللي بتسلمها، وتقدروا تكتبوا لبعض رسايل. وبيشوف كمان <b>منشوراتك في المجتمع في مادته</b> وتعليقات الطلاب عليها، عشان يرشّحها أو يصححها أو يخفي اللي مينفعش. باقي المواد والملاحظات والشاتات مش بيشوفها. لما تخرج من الفصل بيقف ده فوراً.</li>
    <li>مدرستك، <b>بس لو مدرس الفصل خلّى الفصل تبع المدرسة</b>، وبيوصلك إشعار ساعتها: إدارة المدرسة ورئيس القسم بيشوفوا نفس اللي مدرس الفصل بيشوفه، في مادة الفصل بس، وممكن يجهزولك جلسات ذكاء اصطناعي.</li>
    <li>صححلي (شركة تانية لتصحيح الورق)، <b>بس لو الربط متاح وإنت وافقت عليه من التطبيق</b>: بتبعت لمسارك ورقك اللي اتصحح واتراجع. لو مدرسك ربط فصله، أسماء الفصل اللي صححلي بعتتها بيشوفها المدرس بس عشان يعرف مين مين، واللي ميتوصلش بيتمسح اسمه بعد 30 يوم. <b>مسارك مش بيبعت لها أي بيانات عنك.</b> ولو مدرسك طلب منها واجبات أو فريق مساعدين، بيوصلها اللي المدرس كتبه في الطلب وعدد الطلاب بس، من غير أي بيانات عن الطلاب. تقدر تفصل في أي وقت وتمسح اللي وصل.</li>
    <li>خدمات بنعتمد عليها: Google Firebase (تسجيل الدخول، قاعدة البيانات، التنبيهات) و Groq (معالجة رسائلك للمساعد الذكي — النص بيتبعت للمعالجة بس). لو جاوبت بصوتك، التسجيل بيتبعت لـ Groq عشان يتحول لنص ومش بنحفظه.</li>
  </ul>
  <h2>حذف بياناتك</h2>
  <p>من جوه التطبيق: <b>حسابي ← حذف الحساب</b> — بيمسح حسابك وكل بياناتك ومنشوراتك وملفاتك نهائياً.
  أو اطلب الحذف من <a href="/delete-account">صفحة حذف الحساب</a>.</p>
  <h2>للتواصل</h2><p>{c}</p>
</section>
<section class="en">
  <h1>Privacy policy — Masark</h1>
  <p>Masark is a study-planning app for preparatory and secondary students. This page explains what we collect and why.</p>
  <h2>What we collect</h2>
  <ul>
    <li><b>Account:</b> name, e-mail address, and profile photo if you sign in with Google or Apple.</li>
    <li><b>Study profile:</b> school stage and year, study hours, and your phone number if you enter it (optional).</li>
    <li><b>Studying:</b> subjects, lectures and your progress, your plan, notes, your explanations and answers in tests and reviews, photos of marked exams and homework you add (sent to Groq to be read), and your points.</li>
    <li><b>Community:</b> the summaries, explanations, photos, PDFs and comments you post, your votes and reports.</li>
    <li><b>Device:</b> a notification token (to send study reminders). When the app fails it reports the kind of error, its place in the code and the
    app's version: never who you are or what you wrote.</li>
    <li><b>A school's request to join:</b> if you register your school: its name and city, and your name, job and phone, so we can call and make sure. A refused request is deleted after 30 days, an unanswered one after 90.</li>
    <li><b>Photos of a question</b> you ask about in the chat are read once and not kept; the question stays in your chat as text.</li>
  </ul>
  <h2>How we use it</h2>
  <p>Only to run the app: organising your studies, the plan, reminders, reviews, the AI assistant, the community and the
  leaderboard. <b>We never sell your data. No ads, no tracking.</b></p>
  <h2>Who can see it</h2>
  <ul>
    <li>Your community posts and comments are visible to students of the same school year, with your first name and last initial.
    The same name appears on leaderboards, and you can hide yourself there.</li>
    <li>Your class teacher, <b>only if you join their class with a Teacher ID</b>: they see your name and, <b>in their subject only</b>, your progress, results, answers, photos of marked papers and of work you hand in; you can also write messages to each other. They also see <b>the community posts you publish in their subject</b>, with the comments on them, to recommend, correct or hide them. They never see your other subjects, notes or chats. It ends at once when you leave the class.</li>
    <li>Your school, <b>only if your teacher makes the class part of it</b>, and you are told when that happens: the school's administrators and the head of the department see what the class teacher sees, in the subject of the class only, and may set up AI sessions for you.</li>
    <li>A parent or teacher, <b>only if you give them a code from the app</b>: they see what you chose (progress, results and
    weaknesses, weekly plan); a teacher also sees your test answers and the photos of marked papers you add (a parent never sees the photos). <b>Only from what you chose to share</b>, a parent also gets a report every week and month,
    and an alert when work is missed or your level changes a lot. Notes, AI chats, community activity, phone number and
    e-mail are never shared. <b>My account → Who can see my data</b> shows who saw what and lets you stop anyone, any time.</li>
    <li>Sahahly (a separate company that corrects papers), <b>only where the connection is on and you agreed to it in the app</b>: it sends Masark your papers once
    they are corrected and reviewed. If your teacher connects a class, only the teacher sees the names Sahahly sent, to say who is who, and a name that was never connected is deleted
    after 30 days. <b>Masark sends it nothing about you.</b> When your teacher orders homework or a team of assistants from it, it receives what the teacher wrote in the
    order and the number of students, nothing about the students. You can disconnect any time and delete what arrived.</li>
    <li>Services we rely on: Google Firebase (sign-in, database, notifications) and Groq (processing your messages to the AI
    assistant — the text is sent only to be processed). When you answer by voice, the recording is sent to Groq to be turned into
    text and we do not keep it.</li>
  </ul>
  <h2>Deleting your data</h2>
  <p>In the app: <b>My account → Delete account</b> permanently deletes your account, all your data, posts and files.
  You can also request it on the <a href="/delete-account">account deletion page</a>.</p>
  <h2>Contact</h2><p>{c}</p>
</section>
""")


@router.get("/delete-account", response_class=HTMLResponse)
def delete_account_page() -> HTMLResponse:
    c = _contact()
    return _page("Masark · Delete your account", f"""
<section class="ar">
  <h1>حذف حسابك في مسارك</h1>
  <h2>من التطبيق (فوراً)</h2>
  <ol><li>افتح مسارك وسجّل دخول.</li><li>من الصفحة الرئيسية اضغط على اللوجو فوق ← <b>حسابي</b>.</li>
  <li>اضغط <b>حذف الحساب</b> وأكّد.</li></ol>
  <h2>من غير التطبيق</h2>
  <p>ابعت إيميل لـ {c} من نفس الإيميل المسجّل بيه، بعنوان «حذف حسابي». هنحذف الحساب خلال 7 أيام ونأكّدلك.</p>
  <h2>إيه اللي بيتمسح</h2>
  <p>كل حاجة نهائياً: الحساب، الملف الدراسي، المواد والمحاضرات، الخطط، الملاحظات، محادثات المساعد، الاختبارات والمراجعات،
  النقاط، منشوراتك وصورك وملفاتك وتعليقاتك في المجتمع. مفيش بيانات بنحتفظ بيها بعد الحذف.</p>
</section>
<section class="en">
  <h1>Delete your Masark account</h1>
  <h2>In the app (immediate)</h2>
  <ol><li>Open Masark and sign in.</li><li>On Home, tap the logo at the top → <b>My account</b>.</li>
  <li>Tap <b>Delete account</b> and confirm.</li></ol>
  <h2>Without the app</h2>
  <p>E-mail {c} from the address you signed up with, subject "Delete my account". We delete the account within 7 days and confirm.</p>
  <h2>What is deleted</h2>
  <p>Everything, permanently: the account, study profile, subjects and lectures, plans, notes, AI chats, tests and reviews,
  points, and your community posts, photos, files and comments. Nothing is kept after deletion, except that our
  daily safety copies of photos and files are overwritten within 14 days. If you use the same
  e-mail for a teacher or parent account on the dashboard, that is a separate account: delete it there.</p>
</section>
""")
