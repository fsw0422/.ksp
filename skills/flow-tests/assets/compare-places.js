/* The places in the code on a sequence page that this map borrows from another run. Each opens in the code of this
   map's own run instead, so a run picked in the bar opens its own code everywhere. A place's links name the commit
   that its page was read at, as ?at=0899852d9046. Where this map's run names another commit of that repository, the
   links name that one, and keep the page's as &from=0899852d9046, so the editor-links server moves the line from
   the page's commit to the run's. */
(function (C) {
  'use strict';
  var AT = /([?&])at=([0-9a-f]+)/, FROM = /[?&]from=([0-9a-f]+)/;

  // A place's link, at this commit instead of its own. A link that names no commit, such as an editor's own link,
  // one that names this commit already, and one that was moved before, stay as they are.
  C.linkAt = function (href, commit) {
    var named = AT.exec(href);
    if (!named || !commit || FROM.test(href) || same(named[2], commit)) return href;
    return href.replace(named[0], named[1] + 'at=' + commit + '&from=' + named[2]);
  };
  function same(one, other) { return one.indexOf(other) === 0 || other.indexOf(one) === 0; }

  // Points the places of a borrowed page at these commits, {repository: commit}, and returns what moved, such as
  // ["client 4c1d2e9"], for the line that says so.
  C.placesAt = function (article, commits) {
    var moved = {};
    article.querySelectorAll('code.place[data-place]').forEach(function (place) {
      var repository = place.dataset.place.split('/')[0], commit = commits[repository];
      var links = place.nextElementSibling, from = '';
      if (!commit || !links || !links.classList.contains('editors')) return;
      links.querySelectorAll('a[href]').forEach(function (link) {
        link.setAttribute('href', C.linkAt(link.getAttribute('href'), commit));
        from = (FROM.exec(link.getAttribute('href')) || [])[1] || from;
      });
      if (!from) return;
      moved[repository] = commit;
      place.title = place.dataset.place + "\nOpens in this run's code, as of " + commit + ': its line moves there from '
        + from + ", the commit that this page was read at.";
    });
    return Object.keys(moved).sort().map(function (repository) { return repository + ' ' + moved[repository].slice(0, 7); });
  };
})(window.FlowCompare = window.FlowCompare || {});
