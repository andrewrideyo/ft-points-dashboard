// Run in a browser tab open on https://www.sofascore.com, with ROUND set to the gameweek.
// Returns "CORNERS:<json>#END" for build_corners.py, padded so the result is saved to a file.
const ROUND = 0;
const get = async (u, n = 4) => { for (let i = 0; i < n; i++) { try { const r = await fetch('/api/v1' + u); if (r.ok) return await r.json(); if (r.status === 404) return null; } catch (e) {} await new Promise(r => setTimeout(r, 2000 * (i + 1))); } throw new Error('Sofascore did not answer: ' + u); };
const pool = async (items, k, f) => { let i = 0; await Promise.all([...Array(k)].map(async () => { while (i < items.length) { await f(items[i++]); await new Promise(r => setTimeout(r, 80)); } })); };
const season = (await get('/unique-tournament/17/seasons')).seasons[0];
const events = (await get(`/unique-tournament/17/season/${season.id}/events/round/${ROUND}`)).events, out = [];
await pool(events.filter(e => e.status.type === 'finished'), 2, async e => {
  const m = { id: e.id, gw: ROUND, home: e.homeTeam.name, away: e.awayTeam.name, c: [] }, shots = await get(`/event/${e.id}/shotmap`), inc = await get(`/event/${e.id}/incidents`), line = await get(`/event/${e.id}/lineups`), stats = await get(`/event/${e.id}/statistics`);
  const ck = stats?.statistics?.find(p => p.period === 'ALL')?.groups.flatMap(g => g.statisticsItems).find(i => i.key === 'cornerKicks'); m.ck = ck ? [ck.homeValue, ck.awayValue] : null;
  m.sh = (shots?.shotmap || []).map(x => [x.isHome ? 1 : 0, x.player?.name, x.timeSeconds, x.xg === undefined ? '' : +x.xg.toFixed(3), x.shotType, x.situation, x.playerCoordinates?.x ?? '', x.playerCoordinates?.y ?? '', x.time, x.addedTime ?? '', x.goalType ?? '']);
  m.g = (inc?.incidents || []).filter(x => x.incidentType === 'goal' && x.incidentClass !== 'ownGoal').map(x => [+x.isHome, x.player?.name ?? '', x.assist1?.name ?? '', x.time, x.addedTime && x.addedTime !== 999 ? x.addedTime : 0]);
  const players = ['home', 'away'].flatMap(s => (line?.[s]?.players || []).filter(p => p.position !== 'G' && p.statistics?.totalPass > 0).map(p => [s, p]));
  await pool(players, 3, async ([s, p]) => { const b = await get(`/event/${e.id}/player/${p.player.id}/rating-breakdown`); for (const q of b?.passes || []) { const c = q.playerCoordinates; if (c.x >= 98 && (c.y <= 3 || c.y >= 97)) m.c.push([s === 'home' ? 1 : 0, p.player.name, p.player.id, c.x, c.y, q.passEndCoordinates?.x ?? '', q.passEndCoordinates?.y ?? '', q.keypass ? 1 : 0, 0, q.eventActionType, q.outcome ? 1 : 0]); } });
  out.push(m);
});
'CORNERS:' + JSON.stringify({ round: ROUND, season: season.name, total: events.length, matches: out }) + '#END' + 'x'.repeat(110000)
