<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<article class="legal">
  <h1>Privacy policy</h1>
  <p class="legal-meta">Last updated <?= View::e(Config::privacyUpdated()) ?></p>

  <p>This policy explains what <?= View::e(Config::operator()) ?> (<?= View::e(Config::siteName()) ?>, "we", "us")
    collects when you visit this site, register, comment, bookmark a story or read the feed, and what we do with it.
    Read it before you register. If you keep using the site after a change, you accept the version then published.</p>

  <h2>Who we are</h2>
  <p><?= View::e(Config::operator()) ?> operates this site, which publishes summaries of public municipal
    meeting records. For any privacy question or request, write to
    <a href="mailto:<?= View::e(Config::privacyEmail()) ?>"><?= View::e(Config::privacyEmail()) ?></a>.</p>

  <h2>What we collect</h2>
  <p>Only what the site needs to work:</p>
  <ul>
    <li><b>Account details</b>: your email address and display name when you register, plus a hashed one-time
      sign-in token. We never store a password; sign-in is by emailed link.</li>
    <li><b>Bookmarks</b>: which stories you saved, tied to your account.</li>
    <li><b>Comments</b>: the text you post, the display name shown with it, the time, and whether it is approved.</li>
    <li><b>Session cookie</b>: a first-party cookie that keeps you signed in for this browser session.</li>
    <li><b>Stay-signed-in cookie</b> (<code>mcn_remember</code>): set only when you tick that box on the sign-in form. It remembers this browser for 30 days, is rotated on each use and is removed when you sign out.</li>
    <li><b>Technical logs</b>: IP address, browser user agent, requested page and time, kept by us and our host for
      security, rate limiting and diagnosing faults.</li>
    <li><b>Newsletter email</b>: your address, if you subscribe.</li>
    <li><b>Advertising and analytics data</b>: collected by third-party vendors as described below.</li>
  </ul>
  <p>We do not ask for your postal address, phone number, date of birth or payment details.</p>

  <h2>Newsletter</h2>
  <p>Signing up is double opt-in: we store your address and email you a confirmation link, and no issue is sent
    until you use it. Every issue carries a one-click unsubscribe link and a <code>List-Unsubscribe</code> header,
    so many mail clients show an unsubscribe control at the top of the message. Each unsubscribe link carries a
    random per-address token that reveals nothing about you (we keep only its hash, and it changes with every issue). Leaving removes you from all future sends immediately;
    the address stays on file in an unsubscribed state so re-subscribing is one click instead of a new record.</p>
  <p>We send through our own mail relay. Delivery faults are logged so a failed send can be traced and resent.</p>

  <h2>Cookies and similar technology</h2>
  <p>We serve two first-party cookies, both strictly for signing in (above). Third parties set their own cookies through advertising and analytics
    embeds. You can block or delete cookies in your browser; signing in will stop working if you block ours.</p>
  <p>Third-party vendors, including Google, use cookies to serve ads based on your prior visits to this and other
    sites. Google's use of advertising cookies lets it and its partners serve ads based on your visit here. You can
    opt out of personalised advertising at
    <a href="https://www.google.com/settings/ads" target="_blank" rel="noopener">Google Ads Settings</a>, and opt out
    of third-party vendor cookies generally at
    <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener">aboutads.info</a> or
    <a href="https://www.youronlinechoices.com/" target="_blank" rel="noopener">youronlinechoices.com</a>.
    Where required we ask for cookie consent before non-essential cookies are set.</p>

  <h2>Why we use it</h2>
  <ul>
    <li>to create and secure your account, and to sign you in;</li>
    <li>to store bookmarks and publish comments;</li>
    <li>to keep the site up, fast and free of abuse;</li>
    <li>to fund the site through advertising;</li>
    <li>to see which stories are read, so we cover what matters;</li>
    <li>to respond when you contact us or exercise a right.</li>
  </ul>
  <p>Our legal bases are your consent (cookies, newsletter), performance of a contract (your account), and our
    legitimate interest in running and funding a news site.</p>

  <h2>Sharing</h2>
  <p>We do not sell your personal data. We share it only with:</p>
  <ul>
    <li><b>Advertising and analytics vendors</b>, such as Google, which receive cookie and device data;</li>
    <li><b>Our hosting and email-delivery providers</b>, which process data on our instructions;</li>
    <li><b>Authorities</b>, where law, a court order or a valid request compels disclosure;</li>
    <li><b>A successor</b>, if the site is merged, sold or transferred.</li>
  </ul>
  <p>Comment text, display name and posting time are public. Your email address is never published.</p>

  <h2>How long we keep it</h2>
  <p>Accounts and bookmarks stay until you delete them or close your account. Comments stay while the story they
    belong to is published, unless you delete them or we remove them. Expired sign-in tokens are cleared
    automatically. Server logs are kept briefly for security, then discarded. Newsletter addresses stay until you
    unsubscribe. Retention may be longer where a backup, dispute or legal duty requires it.</p>

  <h2>Security</h2>
  <p>We use TLS, hashed tokens, prepared database queries and escaped output, and we limit what each part of the
    system can reach. No site is perfectly secure: if a breach affects you, we will tell you as required by
    applicable law.</p>

  <h2>Your rights</h2>
  <p>Subject to your jurisdiction, including the GDPR and the CCPA/CPRA where they apply, you may ask to see,
    correct, export or delete your data, to withdraw consent, and to object to processing based on legitimate
    interest. Write to <a href="mailto:<?= View::e(Config::privacyEmail()) ?>"><?= View::e(Config::privacyEmail()) ?></a>;
    we answer within the period the law allows. You may also complain to your local supervisory authority. We do not
    sell personal data, so no "Do Not Sell" opt-out is needed, though you can still opt out of ad personalisation as
    above.</p>

  <h2>Children</h2>
  <p>The site is intended for general audiences and not for children under 13. If a child under 13 registers and we
    learn of it, we will delete the account on request.</p>

  <h2>International transfers</h2>
  <p>We and our vendors may process data outside your country, including in the United States, under the standard
    contractual safeguards our vendors publish.</p>

  <h2>Your content</h2>
  <p>You keep ownership of what you post. By posting a comment or bookmark you grant us a non-exclusive, worldwide,
    royalty-free licence to store, display and reproduce it on the site and in feeds, and to quote it in coverage.
    You are responsible for it: it must be yours to post, and free of spam, malware and unlawful matter. We may
    moderate, edit for length or clarity, or remove any comment, without notice and without that being a breach.</p>

  <h2>Editorial accuracy</h2>
  <p>Stories are written from public meeting documents and may be summarised, condensed or drafted with the help of
    automated tooling before an editor pass. They can contain errors. The official record of a meeting (the minute,
    packet or recording held by the public body) governs if the two differ. Nothing here is legal, financial or
    professional advice.</p>

  <h2>Third-party links</h2>
  <p>We link to source documents and other sites. Their privacy practices are theirs, and this policy does not
    cover them.</p>

  <h2>Disclaimer and limitation of liability</h2>
  <p>The site and its content are provided "as is" and "as available", without warranties of any kind, express or
    implied, including fitness for a particular purpose, accuracy or uninterrupted availability. To the fullest
    extent the law allows, <?= View::e(Config::operator()) ?> is not liable for indirect, incidental, special,
    consequential or punitive damages, nor for lost profits, data or goodwill, arising from use of or inability to
    use the site; and our total liability in any matter is limited to the greater of the amount you paid us in the
    previous twelve months or one hundred US dollars (US$100). Some jurisdictions do not allow parts of this limit,
    in which case the limit applies to the greatest extent permitted.</p>

  <h2>Indemnity</h2>
  <p>You agree to indemnify <?= View::e(Config::operator()) ?> against claims, losses and reasonable legal costs
    arising from your comments or bookmarks, your breach of this policy, or your infringement of a third party's
    rights.</p>

  <h2>Changes</h2>
  <p>We may replace this policy as the site changes. The date above always shows the current version, and material
    changes are announced on the site. Continued use after a change means acceptance. If any provision is held
    unenforceable, the rest stays in force.</p>

  <h2>Governing law</h2>
  <p>This policy and any dispute arising from it are governed by the laws of Arizona, United States, without
    regard to conflict-of-law rules, and the courts there have exclusive jurisdiction.</p>

  <p class="legal-foot">Questions, or a request about your data:
    <a href="mailto:<?= View::e(Config::privacyEmail()) ?>"><?= View::e(Config::privacyEmail()) ?></a>.</p>
</article>
