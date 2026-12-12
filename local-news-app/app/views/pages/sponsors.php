<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<article class="legal">
  <h1>Sponsor <?= View::e(Config::siteName()) ?></h1>
  <p class="legal-meta">Advertising and sponsorships</p>

  <p>We welcome paid advertising. Sponsorships and display ads are how this site pays for the work behind every
    story, from the public records requests and document reading to the hosting, mail and tooling that keep it
    online. If you want your business in front of readers who follow what their own council actually decides, this
    is the place to ask.</p>

  <h2>Who reads this</h2>
  <p>Readers arrive from search looking for a specific city and a specific decision: a rate change, a contract, a
    rezone, a road project, a budget vote. They are residents, business owners, local candidates and people who
    check the record before they speak at a meeting. Coverage is organised by city, so a placement can sit in
    front of one town rather than the whole state.</p>

  <h2>What you can sponsor</h2>
  <p>Tell us what you have in mind and we will confirm the exact placement, size and dates before anything runs.
    The usual options:</p>
  <ul>
    <li><b>Display placement</b> on the pages readers use most, the front page, city listings and article pages.</li>
    <li><b>City sponsorship</b>: your business attached to one city's coverage for a set period.</li>
    <li><b>Newsletter sponsorship</b>: a short block in an issue that goes to subscribers who asked for it.</li>
    <li><b>Section sponsorship</b>: Top Stories, Features or Video, where the fit is good.</li>
    <li><b>Local notice</b>: an event, opening, hiring notice or public announcement in plain text.</li>
  </ul>
  <p>Rates depend on the placement and how long it runs, and they change as the audience grows, so ask for the
    current sheet rather than working from an old number.</p>

  <h2>How advertising sits beside the news</h2>
  <p>Advertising is labelled as advertising and kept apart from reporting. A sponsor buys space, never coverage:
    nothing you buy changes what we write about a meeting, a vote or a contract, and a sponsor is not quoted as an
    endorsement. We choose the advertisers we run, so we may decline a booking that does not fit the site, and we
    may stop a placement that breaks these lines.</p>

  <h2>What we need from you</h2>
  <ul>
    <li>The dates you want, and the city or section you want to sit in.</li>
    <li>Creative in a common image format, with the text you want shown, and a link address.</li>
    <li>A name and address for the invoice.</li>
  </ul>
  <p>Send artwork in good time. We check every placement on a real page before it goes live, and a late file
    moves the start date rather than the layout.</p>

  <h2>Booking and payment</h2>
  <p>Write to <a href="mailto:<?= View::e(Config::sponsorEmail()) ?>"><?= View::e(Config::sponsorEmail()) ?></a>
    with what you have in mind. We reply with availability and a price, and a placement is booked when we confirm it
    in writing. Payment is by invoice before the run starts unless we agree otherwise. A placement that is cut
    short by us is credited for the days it did not run.</p>

  <h2>Small print</h2>
  <p>Advertising is a commercial arrangement with <?= View::e(Config::operator()) ?>, separate from your use of the
    site. It is not an endorsement by us, and it gives no right to use our name, logo or article text in your own
    marketing without written permission. Ads served by third-party vendors may set cookies, which the
    <a href="/privacy">privacy policy</a> describes, and the
    <a href="/terms">terms of service</a> govern the site itself.</p>

  <p class="legal-foot">To book, or to ask what is available:
    <a href="mailto:<?= View::e(Config::sponsorEmail()) ?>"><?= View::e(Config::sponsorEmail()) ?></a>.</p>
</article>
