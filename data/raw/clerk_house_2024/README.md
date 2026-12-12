# 2024 U.S. House returns (Clerk of the House)

- File: `statistics2024.pdf`, "Statistics of the Presidential and Congressional Election of November 5, 2024",
  Office of the Clerk, U.S. House of Representatives. Published 2025-03-10 (PDF modified 2025-03-19), 87 pages,
  compiled from each state's certified returns.
- Source URL: https://clerk.house.gov/member_info/electionInfo/2024/statistics2024.pdf
  (linked from https://clerk.house.gov/Votes/ElectionStatistics)
- Downloaded: 2026-12-10
- sha256: `d4ba800fc17135b616ae556c92861080ab962d95916ace34b546c5aac824aec4` (608,100 bytes)
- Read by: `pipeline/build_current_house_baseline.py` (checks the hash, extracts text with `pdftotext -layout`).

Why not MEDSL: the MIT Election Data and Science Lab "U.S. House 1976–2024" (Harvard Dataverse,
doi:10.7910/DVN/IG0UN2, version 15.0, released 2026-03-09, file `1976-2024-house.tab`, md5
a9566ac393913a1af343284e837c17bb) needs a guestbook response with name, email, institution and position
before download (guestbook 458). The FEC has not published 2024 House results (only presidential, as of
2026-12-10). To use MEDSL instead, download that file by hand into a new `data/raw/medsl_house/`.

Florida and Oklahoma do not print unopposed candidates on the ballot, so FL-20 and OK-3 carry no vote counts.
