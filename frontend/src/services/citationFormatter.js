/**
 * Deterministic academic citation formatter.
 * Formats user-provided or uploaded paper metadata into APA 7th, IEEE, MLA 9th, and BibTeX.
 */

function parseAuthors(rawAuthors) {
  if (!rawAuthors || !rawAuthors.trim()) return [];
  return rawAuthors
    .split(/[,;]|\band\b/i)
    .map((name) => name.trim())
    .filter(Boolean);
}

function formatApaAuthor(fullName) {
  const parts = fullName.split(/\s+/).filter(Boolean);
  if (parts.length <= 1) return fullName;
  const lastName = parts[parts.length - 1];
  const initials = parts
    .slice(0, -1)
    .map((p) => `${p[0].toUpperCase()}.`)
    .join(' ');
  return `${lastName}, ${initials}`;
}

function formatIeeeAuthor(fullName) {
  const parts = fullName.split(/\s+/).filter(Boolean);
  if (parts.length <= 1) return fullName;
  const lastName = parts[parts.length - 1];
  const initials = parts
    .slice(0, -1)
    .map((p) => `${p[0].toUpperCase()}.`)
    .join(' ');
  return `${initials} ${lastName}`;
}

function formatMlaFirstAuthor(fullName) {
  const parts = fullName.split(/\s+/).filter(Boolean);
  if (parts.length <= 1) return fullName;
  const lastName = parts[parts.length - 1];
  const rest = parts.slice(0, -1).join(' ');
  return `${lastName}, ${rest}`;
}

function makeBibKey(authors, year, title) {
  const firstAuthorLast = authors.length
    ? authors[0].split(/\s+/).slice(-1)[0].toLowerCase().replace(/[^a-z0-9]/g, '')
    : 'unknown';
  const cleanYear = (year || 'nd').toString().replace(/[^0-9]/g, '') || 'nd';
  const firstWord = (title || 'paper')
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, '')
    .trim()
    .split(/\s+/)[0] || 'paper';
  return `${firstAuthorLast}${cleanYear}${firstWord}`;
}

export function validateCitationInput(data) {
  const errors = {};
  if (!data.title?.trim()) {
    errors.title = 'Paper title is required.';
  }
  if (!data.authors?.trim()) {
    errors.authors = 'At least one author name is required.';
  }
  if (!data.year?.toString().trim()) {
    errors.year = 'Publication year is required.';
  } else if (!/^\d{4}$/.test(data.year.toString().trim())) {
    errors.year = 'Enter a valid 4-digit year (e.g., 2024).';
  }
  return errors;
}

export function formatCitations(metadata) {
  const title = (metadata.title || '').trim();
  const year = (metadata.year || '').toString().trim();
  const venue = (metadata.venue || '').trim();
  const volume = (metadata.volume || '').trim();
  const pages = (metadata.pages || '').trim();
  const doi = (metadata.doi || '').trim();
  const url = (metadata.url || '').trim();
  const authors = parseAuthors(metadata.authors);

  // APA 7th Edition
  const apaAuthors = authors.map(formatApaAuthor);
  let apaAuthorStr = '';
  if (apaAuthors.length === 1) {
    apaAuthorStr = apaAuthors[0];
  } else if (apaAuthors.length === 2) {
    apaAuthorStr = `${apaAuthors[0]}, & ${apaAuthors[1]}`;
  } else if (apaAuthors.length > 2) {
    apaAuthorStr = `${apaAuthors.slice(0, -1).join(', ')}, & ${apaAuthors[apaAuthors.length - 1]}`;
  }
  const apaParts = [
    `${apaAuthorStr} (${year}).`,
    `${title}.`,
    venue ? `${venue}${volume ? `, ${volume}` : ''}${pages ? `, ${pages}` : ''}.` : '',
    doi ? `https://doi.org/${doi.replace(/^https?:\/\/doi\.org\//i, '')}` : url,
  ].filter(Boolean);

  // IEEE
  const ieeeAuthors = authors.map(formatIeeeAuthor);
  const ieeeAuthorStr =
    ieeeAuthors.length > 1
      ? `${ieeeAuthors.slice(0, -1).join(', ')}, and ${ieeeAuthors[ieeeAuthors.length - 1]}`
      : ieeeAuthors[0] || '';
  const ieeeParts = [
    `${ieeeAuthorStr},`,
    `"${title},"`,
    venue ? `${venue},` : '',
    volume ? `vol. ${volume},` : '',
    pages ? `pp. ${pages},` : '',
    `${year}.`,
    doi ? `doi: ${doi.replace(/^https?:\/\/doi\.org\//i, '')}.` : '',
  ].filter(Boolean);

  // MLA 9th Edition
  let mlaAuthorStr = '';
  if (authors.length === 1) {
    mlaAuthorStr = formatMlaFirstAuthor(authors[0]);
  } else if (authors.length === 2) {
    mlaAuthorStr = `${formatMlaFirstAuthor(authors[0])}, and ${authors[1]}`;
  } else if (authors.length > 2) {
    mlaAuthorStr = `${formatMlaFirstAuthor(authors[0])}, et al.`;
  }
  const mlaParts = [
    `${mlaAuthorStr}.`,
    `"${title}."`,
    venue ? `${venue},` : '',
    volume ? `vol. ${volume},` : '',
    `${year}${pages ? `, pp. ${pages}` : ''}.`,
    doi ? `https://doi.org/${doi.replace(/^https?:\/\/doi\.org\//i, '')}` : url,
  ].filter(Boolean);

  // BibTeX
  const bibKey = makeBibKey(authors, year, title);
  const bibAuthors = authors.join(' and ');
  const bibLines = [
    `@article{${bibKey},`,
    `  author  = {${bibAuthors}},`,
    `  title   = {${title}},`,
    venue ? `  journal = {${venue}},` : null,
    `  year    = {${year}},`,
    volume ? `  volume  = {${volume}},` : null,
    pages ? `  pages   = {${pages}},` : null,
    doi ? `  doi     = {${doi.replace(/^https?:\/\/doi\.org\//i, '')}},` : null,
    url ? `  url     = {${url}},` : null,
    `}`,
  ].filter(Boolean);

  return {
    apa: apaParts.join(' '),
    ieee: ieeeParts.join(' '),
    mla: mlaParts.join(' '),
    bibtex: bibLines.join('\n'),
  };
}
