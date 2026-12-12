<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<article class="legal">
  <h1>Terms of service</h1>
  <p class="legal-meta">Last updated <?= View::e(Config::termsUpdated()) ?></p>

  <p>These terms are the agreement between you and <?= View::e(Config::operator()) ?> (<?= View::e(Config::siteName()) ?>,
    "we", "us") for use of this site, its feeds and its newsletters. By reading, registering, commenting or
    subscribing you accept them. If you do not accept them, use of the site is not licensed and you should stop.</p>

  <h2>What this site is</h2>
  <p>We publish news articles written from public municipal meeting agendas, packets, minutes and recordings, with
    links to the documents used. The articles are our own reporting and commentary about those records.</p>

  <h2>Machine-assisted writing, and mistakes</h2>
  <p>Articles are reported from public documents and then enhanced with machine intelligence to make them easier to
    read. That tooling helps with length, plain wording and readability. It can also introduce errors of accuracy,
    omission, emphasis or tone, and a name, figure, date or attribution can be wrong even when the source document
    holds the right one.</p>
  <p>Read every article as a summary, not as a record. The official document or recording held by the public body
    governs if the two differ, and you should check it before relying on any detail for a legal, financial, business
    or personal decision. We correct mistakes when we find them, but we are under no obligation to update an article
    after publication, and an article may be out of date at the moment you read it.</p>

  <h2>Using the site</h2>
  <p>You may read, share links to, and quote short extracts of our articles with attribution and a link. Everything
    else needs our written permission. In particular you may not copy or republish whole articles, scrape or harvest
    the site by automated means outside our feed and robots rules, resell or syndicate the content, frame it as your
    own, or use the site's name or logo in a way that suggests endorsement.</p>

  <h2>Accounts</h2>
  <p>Sign-in is by emailed link, so the address you register must be yours and reachable. You are responsible for
    activity under your account. Keep one account per person, and tell us if you believe it has been used without
    your permission. We may suspend or close an account that breaks these terms or is used to abuse the site.</p>

  <h2>Comments and other content you post</h2>
  <p>You keep ownership of what you post. By posting, you grant us a non-exclusive, worldwide, royalty-free licence to
    store, display, reproduce and quote it on the site and in feeds, for as long as it stays published. You confirm it
    is yours to post and is free of spam, malware and unlawful material. You are responsible for it and for any claim
    it attracts.</p>
  <p>Comments are public and are published as posted. We may moderate, edit for length or clarity, or remove any
    comment at any time, with or without notice, and that is not a breach of these terms. We do not endorse comments
    by readers and are not responsible for them.</p>

  <h2>Newsletter and feeds</h2>
  <p>The newsletter is sent on a double opt-in basis and every issue carries a one-click unsubscribe. Our feed may be
    read by feed readers and aggregators; it may change or be withdrawn. Mail you receive from us is a service
    message, not an offer or a contract.</p>

  <h2>Advertising and third-party links</h2>
  <p>The site carries advertising and links to other sites, including source documents. We do not control those sites
    or their content, we do not endorse them, and their terms and privacy practices apply to you. Advertisements are
    placed by third parties and are not our recommendation or guarantee of any product or service.</p>

  <h2>No professional advice</h2>
  <p>Nothing here is legal, financial, tax, medical or other professional advice, and no article creates a
    professional relationship. Take advice from a qualified person before acting on anything you read.</p>

  <h2>Our content and copyright</h2>
  <p>The articles, the site design and the site marks belong to us or are used with permission. If you believe
    something on the site infringes your copyright, write to
    <a href="mailto:<?= View::e(Config::privacyEmail()) ?>"><?= View::e(Config::privacyEmail()) ?></a> with the work
    identified, the address of the material complained of, your contact details and a statement that you are the
    owner or authorised to act for the owner. We will remove or restore material as the law requires, and we may
    remove it while we look into a claim.</p>

  <h2>Availability and changes</h2>
  <p>The site is offered as it is and when it is available. We may change, suspend or withdraw any part of it,
    including a feature, a page or the whole site, at any time. We do not promise that it will be uninterrupted,
    that the archive will stay online, or that any article will remain available at a given address.</p>

  <h2>Disclaimer of warranties</h2>
  <p>To the fullest extent the law allows, the site and its content are provided "as is" and "as available", without
    warranties of any kind, express or implied, including accuracy, completeness, timeliness, fitness for a
    particular purpose, title, quiet enjoyment and non-infringement.</p>

  <h2>Limitation of liability</h2>
  <p>To the fullest extent the law allows, <?= View::e(Config::operator()) ?> is not liable for indirect, incidental,
    special, consequential, exemplary or punitive damages, nor for lost profits, lost revenue, lost data, lost
    goodwill or business interruption, arising from the site, its content or these terms, whether the claim sounds
    in contract, tort, statute or otherwise, and whether or not we were told of the possibility. Our total liability
    in any matter is limited to the greater of the amount you paid us in the previous twelve months or one hundred US
    dollars (US$100). Where a jurisdiction does not allow part of this limit, it applies to the greatest extent
    permitted.</p>
  <p>The site publishes about public bodies but does not act for them, is not affiliated with them unless stated, and
    is not responsible for their records, decisions or omissions.</p>

  <h2>Indemnity</h2>
  <p>You agree to indemnify and hold harmless <?= View::e(Config::operator()) ?>, its owner, contributors and
    suppliers against claims, losses, liabilities and reasonable legal costs arising from your use of the site, the
    content you post, your breach of these terms, or your infringement of anyone else's rights.</p>

  <h2>Ending the agreement</h2>
  <p>You may stop using the site at any time. We may end or suspend your access if you break these terms or if we
    withdraw the site. The sections on your content, disclaimers, liability, indemnity and governing law survive.</p>

  <h2>Governing law and disputes</h2>
  <p>These terms and any dispute arising from them or from the site are governed by the laws of Arizona, United
    States, without regard to its conflict-of-law rules. You and we agree to bring any dispute only in the state or
    federal courts located in Arizona, and each of us consents to their jurisdiction and venue.</p>

  <h2>General</h2>
  <p>These terms, with the <a href="/privacy">privacy policy</a>, are the whole agreement between us on this subject
    and replace anything said before. If a provision is held unenforceable, it is read down or cut out and the rest
    stays in force. A delay in enforcing a term is not a waiver of it. We may transfer our rights and obligations to
    a successor. A person who is not a party has no rights under these terms.</p>

  <h2>Changes to these terms</h2>
  <p>We may replace these terms as the site changes. The date above always shows the version in force, and continued
    use after a change means you accept it. If you do not accept a change, stop using the site.</p>

  <p class="legal-foot">Questions about these terms:
    <a href="mailto:<?= View::e(Config::privacyEmail()) ?>"><?= View::e(Config::privacyEmail()) ?></a>.</p>
</article>
