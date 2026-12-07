import type { Page, Request } from '@playwright/test';

export type SeenRequest = {
  method: string;
  url: string;
  status?: number;
  failed?: string;
  sent?: string;
  answer?: string;
};

const RECORDED = new Set(['fetch', 'xhr']);
const TEXT_BODY = /json|text|x-www-form-urlencoded/i;
const SECRET =
  /pass(word|code|phrase)?|secret|token|api[-_]?key|private[-_]?key|auth|cookie|session|csrf|credential|bearer|signature/i;
const SECRET_WORDS = new Set(['pin', 'pwd', 'jwt', 'otp', 'cvv', 'cvc', 'ssn', 'key']);
const WORDS = /[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])/g;
const INLINE = /([\w-]+)(\s*[:=]\s*)("[^"]*"|'[^']*'|[^\s,&)}\]]+)/g;
const TOKEN = /\beyJ[\w-]+\.[\w-]+\.[\w-]+/g;
const BEARER = /(\bbearer\s+)\S+/gi;
const PATH_TOKEN = /^(?=.*[A-Za-z])(?=.*\d)[\w-]{20,}$/;
const PIECE = /"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g;
const NUMBER = /"\\u0000([^"]*)"/g;
const HIDDEN = '****';
const LONGEST = 1000;
const MOST_READ = 1_000_000;

// A short name, such as pin, counts only as a word of its own, such as in userPin, and not in shipping.
const isSecret = (name: string) =>
  SECRET.test(name) || (name.match(WORDS) ?? []).some((word) => SECRET_WORDS.has(word.toLowerCase()));

const hiddenIn = (text: string) =>
  text
    .replace(TOKEN, HIDDEN)
    .replace(BEARER, `$1${HIDDEN}`)
    .replace(INLINE, (all, name: string, between: string) => (isSecret(name) ? `${name}${between}${HIDDEN}` : all));

const hidden = (value: unknown): unknown => {
  if (typeof value === 'string') return hiddenIn(value);
  if (Array.isArray(value)) return value.map(hidden);
  if (value === null || typeof value !== 'object') return value;
  return Object.fromEntries(
    Object.entries(value).map(([key, inner]) => [key, isSecret(key) ? HIDDEN : hidden(inner)]),
  );
};

// In a JSON body, the value under a name that sounds secret is hidden at any depth, and every number stays as it
// was sent, inside a marker while the body is data. In any text, a token is hidden, and so is the value after a
// secret name, such as password=x in a form.
export const masked = (body: string | null | undefined): string => {
  if (!body?.trim()) return '';
  let text: string;
  try {
    const marked = body.replace(PIECE, (piece) => (piece.startsWith('"') ? piece : `"\\u0000${piece}"`));
    text = JSON.stringify(hidden(JSON.parse(marked))).replace(NUMBER, '$1');
  } catch {
    text = hiddenIn(body.split(/\s+/).filter(Boolean).join(' '));
  }
  return text.length <= LONGEST ? text : `${text.slice(0, LONGEST)}…`;
};

// Each piece of a path that may be secret is hidden: a long token, a piece with a digit after a secret name, such
// as /password-reset/<code>, and a secret path parameter, such as ;jsessionid=…
const hiddenPath = (path: string) =>
  path
    .split('/')
    .map((piece, place, pieces) =>
      PATH_TOKEN.test(piece) || (place > 0 && isSecret(pieces[place - 1]) && /\d/.test(piece)) ? HIDDEN : hiddenIn(piece),
    )
    .join('/');

// A request that a test sent itself, such as to an API, for a text step: kept as the recorder keeps the browser's,
// with only its path, each piece that may be secret hidden, and its bodies masked.
export const keptRequest = (request: Omit<SeenRequest, 'url'> & { url: string | URL }): SeenRequest => {
  const { method, status, failed } = request;
  const [sent, answer] = [masked(request.sent), masked(request.answer)];
  return {
    method,
    url: hiddenPath(new URL(request.url, 'http://localhost').pathname),
    ...(status === undefined ? {} : { status }),
    ...(failed ? { failed } : {}),
    ...(sent ? { sent } : {}),
    ...(answer ? { answer } : {}),
  };
};

const hostOf = (address: string) => {
  try {
    return new URL(address).hostname;
  } catch {
    return '';
  }
};

// The page's own site: its host, a host under it, or the host it is under, such as api.example.com for example.com.
const sameSite = (address: string, page: string) => {
  const [one, other] = [hostOf(address), hostOf(page)];
  return one !== '' && other !== '' && (one === other || one.endsWith(`.${other}`) || other.endsWith(`.${one}`));
};

const isText = (type: string | undefined) => Boolean(type && TEXT_BODY.test(type));

// An answer is read only when it is text, and no larger than MOST_READ by its length, so a picture or an audio
// file costs nothing.
const readable = (headers: Record<string, string>) =>
  isText(headers['content-type']) && Number(headers['content-length'] ?? 0) <= MOST_READ;

// The requests that the page sends to its own site, and their answers, for the step that they bring up. Each
// keeps its method, its path, its status or why it failed, and its text bodies, masked. No header, and no body of
// a request that started while a secret was being typed.
export class RequestRecorder {
  private readonly started = new Map<Request, number>();
  private readonly quiet = new WeakSet<Request>();
  private ended: Promise<[number, SeenRequest] | null>[] = [];
  private count = 0;

  constructor(
    private readonly page: Page,
    private readonly secretShowing: () => boolean,
  ) {
    page.on('request', (request) => this.start(request));
    page.on('requestfinished', (request) => this.ended.push(this.read(request)));
    page.on('requestfailed', (request) => this.ended.push(this.read(request)));
  }

  async take(): Promise<SeenRequest[]> {
    const ended = (await Promise.all(this.ended.splice(0))).filter((each) => each !== null);
    return ended.sort(([one], [other]) => one - other).map(([, request]) => request);
  }

  private start(request: Request): void {
    if (!RECORDED.has(request.resourceType()) || !sameSite(request.url(), this.page.url())) return;
    this.started.set(request, this.count++);
    if (this.secretShowing()) this.quiet.add(request);
  }

  private async read(request: Request): Promise<[number, SeenRequest] | null> {
    const number = this.started.get(request);
    if (number === undefined) return null;
    this.started.delete(request);
    const response = await request.response().catch(() => null);
    const seen: SeenRequest = { method: request.method(), url: hiddenPath(new URL(request.url()).pathname) };
    if (response) seen.status = response.status();
    const failure = request.failure();
    if (failure) seen.failed = failure.errorText;
    if (this.quiet.has(request)) return [number, seen];
    const sent = isText(request.headers()['content-type']) ? masked(request.postData()) : '';
    const answer = response && readable(response.headers()) ? await response.text().catch(() => null) : null;
    const answered = masked(answer);
    return [number, { ...seen, ...(sent ? { sent } : {}), ...(answered ? { answer: answered } : {}) }];
  }
}
