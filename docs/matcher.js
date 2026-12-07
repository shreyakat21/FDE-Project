/*
 * Client-side port of ticket_matcher.py, so this static page can run the
 * same TF-IDF + cosine-similarity matching entirely in the browser, with
 * no backend. It's a close reimplementation of scikit-learn's
 * TfidfVectorizer defaults (smooth IDF, L2 norm, English stopwords,
 * min token length 2) -- not guaranteed to be byte-identical to the
 * Python version's scores, but produces the same rankings on this dataset.
 */

// Same stopword set scikit-learn's TfidfVectorizer(stop_words="english") uses.
const STOP_WORDS = new Set([
  "a","about","above","across","after","afterwards","again","against","all","almost","alone",
  "along","already","also","although","always","am","among","amongst","amoungst","amount","an",
  "and","another","any","anyhow","anyone","anything","anyway","anywhere","are","around","as",
  "at","back","be","became","because","become","becomes","becoming","been","before","beforehand",
  "behind","being","below","beside","besides","between","beyond","bill","both","bottom","but",
  "by","call","can","cannot","cant","co","con","could","couldnt","cry","de","describe","detail",
  "do","done","down","due","during","each","eg","eight","either","eleven","else","elsewhere",
  "empty","enough","etc","even","ever","every","everyone","everything","everywhere","except",
  "few","fifteen","fifty","fill","find","fire","first","five","for","former","formerly","forty",
  "found","four","from","front","full","further","get","give","go","had","has","hasnt","have",
  "he","hence","her","here","hereafter","hereby","herein","hereupon","hers","herself","him",
  "himself","his","how","however","hundred","i","ie","if","in","inc","indeed","interest","into",
  "is","it","its","itself","keep","last","latter","latterly","least","less","ltd","made","many",
  "may","me","meanwhile","might","mill","mine","more","moreover","most","mostly","move","much",
  "must","my","myself","name","namely","neither","never","nevertheless","next","nine","no",
  "nobody","none","noone","nor","not","nothing","now","nowhere","of","off","often","on","once",
  "one","only","onto","or","other","others","otherwise","our","ours","ourselves","out","over",
  "own","part","per","perhaps","please","put","rather","re","same","see","seem","seemed",
  "seeming","seems","serious","several","she","should","show","side","since","sincere","six",
  "sixty","so","some","somehow","someone","something","sometime","sometimes","somewhere","still",
  "such","system","take","ten","than","that","the","their","them","themselves","then","thence",
  "there","thereafter","thereby","therefore","therein","thereupon","these","they","thick","thin",
  "third","this","those","though","three","through","throughout","thru","thus","to","together",
  "too","top","toward","towards","twelve","twenty","two","un","under","until","up","upon","us",
  "very","via","was","we","well","were","what","whatever","when","whence","whenever","where",
  "whereafter","whereas","whereby","wherein","whereupon","wherever","whether","which","while",
  "whither","who","whoever","whole","whom","whose","why","will","with","within","without",
  "would","yet","you","your","yours","yourself","yourselves",
]);

function tokenize(text) {
  const words = (text || "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter((w) => w.length >= 2 && !STOP_WORDS.has(w));
  return words;
}

function ticketText(ticket) {
  return `${ticket.subject || ""} ${ticket.description || ""}`;
}

function l2Normalize(vec) {
  let normSq = 0;
  for (const v of Object.values(vec)) normSq += v * v;
  const norm = Math.sqrt(normSq) || 1;
  const out = {};
  for (const [k, v] of Object.entries(vec)) out[k] = v / norm;
  return out;
}

function dot(a, b) {
  let sum = 0;
  const [small, big] = Object.keys(a).length < Object.keys(b).length ? [a, b] : [b, a];
  for (const k of Object.keys(small)) {
    if (k in big) sum += small[k] * big[k];
  }
  return sum;
}

class TicketMatcher {
  constructor(historicalTickets) {
    this.historicalTickets = historicalTickets;
    this._fit();
  }

  _fit() {
    const docsTokens = this.historicalTickets.map((t) => tokenize(ticketText(t)));
    const docFreq = {};
    for (const tokens of docsTokens) {
      for (const term of new Set(tokens)) {
        docFreq[term] = (docFreq[term] || 0) + 1;
      }
    }
    const n = this.historicalTickets.length;
    this.idf = {};
    for (const [term, df] of Object.entries(docFreq)) {
      // scikit-learn's smooth_idf=True formula
      this.idf[term] = Math.log((1 + n) / (1 + df)) + 1;
    }

    this.vectors = docsTokens.map((tokens) => this._vectorize(tokens));
  }

  _vectorize(tokens) {
    const tf = {};
    for (const term of tokens) tf[term] = (tf[term] || 0) + 1;
    const tfidf = {};
    for (const [term, count] of Object.entries(tf)) {
      if (term in this.idf) tfidf[term] = count * this.idf[term];
    }
    return l2Normalize(tfidf);
  }

  findSimilar(newTicket, topN = 3) {
    const queryVec = this._vectorize(tokenize(ticketText(newTicket)));
    const scored = this.historicalTickets.map((ticket, i) => ({
      ticket,
      score: dot(queryVec, this.vectors[i]),
    }));
    scored.sort((a, b) => b.score - a.score);
    return scored.slice(0, topN);
  }

  hasStrongMatch(matches, threshold) {
    return matches.length > 0 && matches[0].score >= threshold;
  }
}
