// Reproduce the operator ordering proposed in answer 23f8d544, not target app code.
// Run: node switchmap-probe.cjs /absolute/path/to/an/installed/rxjs
const assert = require('node:assert/strict');
const { Subject, EMPTY, filter, switchMap, finalize } = require(process.argv[2]);

function exercise(filterBeforeSwitch) {
  const triggers = new Subject();
  const currentCompanyResponse = new Subject();
  const trace = [];
  const relevant = company => company === 'B';
  const source = filterBeforeSwitch ? triggers.pipe(filter(relevant)) : triggers;
  const subscription = source.pipe(switchMap(company => {
    if (!relevant(company)) return EMPTY;
    trace.push('B load subscribed');
    return currentCompanyResponse.pipe(finalize(() => trace.push('B load unsubscribed')));
  })).subscribe(value => trace.push(value));
  triggers.next('B');
  triggers.next('A'); // Late result of a write started before switching companies.
  currentCompanyResponse.next('B data delivered');
  subscription.unsubscribe();
  return trace;
}

const proposed = exercise(false);
const corrected = exercise(true);
assert(!proposed.includes('B data delivered'));
assert(corrected.includes('B data delivered'));
console.log(JSON.stringify({
  rxjsVersion: require(process.argv[2] + '/package.json').version,
  proposed, corrected,
  conclusion: 'Filter stale triggers before switchMap to preserve the current load.'
}, null, 2));
