import csv
import os
import json

CSV_FILE = "all_companies_contacts.csv"
HTML_FILE = "companies_dashboard.html"


def generate_html():
    if not os.path.exists(CSV_FILE):
        print(f"ERROR: '{CSV_FILE}' not found. Run crawler.py first.")
        return

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    print(f"Loaded {len(rows)} companies from {CSV_FILE}")

    # Convert rows to JSON for embedding in HTML
    data_json = json.dumps(rows, ensure_ascii=False)

    total_websites = sum(1 for r in rows if r.get("Prospect Website"))
    total_contacts = sum(1 for r in rows if r.get("Contact Person & Designation"))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Companies Dashboard - {len(rows)} Companies</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #0f1117;
            color: #e1e4e8;
            padding: 20px;
        }}
        .header {{
            text-align: center;
            padding: 30px 20px;
            background: linear-gradient(135deg, #1a1f36, #2d1b69);
            border-radius: 16px;
            margin-bottom: 20px;
            border: 1px solid #30363d;
        }}
        .header h1 {{
            font-size: 28px;
            color: #58a6ff;
            margin-bottom: 8px;
        }}
        .header .stats {{
            font-size: 16px;
            color: #8b949e;
        }}
        .header .stats span {{
            color: #3fb950;
            font-weight: bold;
            font-size: 20px;
        }}
        .controls {{
            display: flex;
            gap: 12px;
            margin-bottom: 20px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .search-box {{
            flex: 1;
            min-width: 250px;
            padding: 12px 16px;
            border: 1px solid #30363d;
            border-radius: 10px;
            background: #161b22;
            color: #e1e4e8;
            font-size: 15px;
            outline: none;
            transition: border-color 0.2s;
        }}
        .search-box:focus {{
            border-color: #58a6ff;
        }}
        .filter-btn {{
            padding: 10px 18px;
            border: 1px solid #30363d;
            border-radius: 10px;
            background: #161b22;
            color: #8b949e;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.2s;
        }}
        .filter-btn:hover, .filter-btn.active {{
            background: #1f6feb;
            color: white;
            border-color: #1f6feb;
        }}
        .filter-btn.hide-used-active {{
            background: #da3633;
            color: white;
            border-color: #da3633;
        }}
        .count-display {{
            padding: 10px 18px;
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 10px;
            color: #3fb950;
            font-weight: bold;
            font-size: 14px;
        }}
        .table-container {{
            overflow-x: auto;
            border-radius: 12px;
            border: 1px solid #30363d;
            background: #161b22;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            min-width: 1000px;
        }}
        th {{
            background: #1c2333;
            color: #58a6ff;
            padding: 14px 12px;
            text-align: left;
            font-size: 13px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            border-bottom: 2px solid #30363d;
            position: sticky;
            top: 0;
            cursor: pointer;
            user-select: none;
            z-index: 10;
        }}
        th:hover {{
            background: #22293a;
        }}
        th .sort-arrow {{
            margin-left: 6px;
            font-size: 10px;
            opacity: 0.5;
        }}
        td {{
            padding: 12px;
            border-bottom: 1px solid #21262d;
            font-size: 14px;
            vertical-align: top;
            cursor: pointer;
            position: relative;
        }}
        td:hover {{
            background: rgba(88, 166, 255, 0.08);
        }}
        tr:hover {{
            background: #1c2333;
        }}
        tr.used-row {{
            opacity: 0.35;
            background: #12151a;
        }}
        tr.used-row td {{
            text-decoration: line-through;
            text-decoration-color: #484f58;
        }}
        tr.used-row .used-check {{
            opacity: 1;
        }}
        .company-name {{
            font-weight: 600;
            color: #f0f6fc;
            max-width: 250px;
        }}
        .website-link {{
            color: #58a6ff;
            text-decoration: none;
            padding: 4px 8px;
            background: #0d1117;
            border-radius: 6px;
            font-size: 12px;
            display: inline-block;
            border: 1px solid #30363d;
            transition: all 0.2s;
        }}
        .website-link:hover {{
            background: #1f6feb;
            color: white;
            border-color: #1f6feb;
        }}
        .phone-link {{
            color: #3fb950;
            text-decoration: none;
            font-family: monospace;
            font-size: 13px;
        }}
        .phone-link:hover {{
            text-decoration: underline;
        }}
        .no-data {{
            color: #484f58;
            font-style: italic;
        }}
        .hidden {{ display: none; }}
        .used-check {{
            width: 20px;
            height: 20px;
            cursor: pointer;
            accent-color: #3fb950;
        }}
        td.check-cell {{
            text-align: center;
            cursor: default;
            width: 40px;
        }}
        td.check-cell:hover {{
            background: transparent;
        }}
        .fill-btn {{
            padding: 4px 10px;
            background: #238636;
            color: white;
            border: 1px solid #2ea043;
            border-radius: 6px;
            cursor: pointer;
            font-size: 12px;
        }}
        .fill-btn:hover {{ background: #2ea043; }}
        .copy-toast {{
            position: fixed;
            bottom: 30px;
            left: 50%;
            transform: translateX(-50%);
            background: #3fb950;
            color: #0f1117;
            padding: 10px 24px;
            border-radius: 10px;
            font-size: 14px;
            font-weight: 600;
            opacity: 0;
            transition: opacity 0.3s;
            z-index: 9999;
            pointer-events: none;
        }}
        .copy-toast.show {{
            opacity: 1;
        }}
        @media (max-width: 768px) {{
            .controls {{ flex-direction: column; }}
            .search-box {{ min-width: 100%; }}
        }}
    </style>
</head>
<body>

<div class="header">
    <h1>Companies Contact Dashboard</h1>
    <div class="stats">
        <span>{len(rows)}</span> companies loaded &nbsp;|&nbsp;
        {total_websites} with websites &nbsp;|&nbsp;
        {total_contacts} with contacts
    </div>
</div>

<div class="controls">
    <input type="text" class="search-box" id="searchBox"
           placeholder="Search company name, location, activity, contact..."
           onkeyup="filterTable()">
    <button class="filter-btn active" onclick="setFilter('all', this)">All</button>
    <button class="filter-btn" onclick="setFilter('website', this)">Has Website</button>
    <button class="filter-btn" onclick="setFilter('contact', this)">Has Contact</button>
    <button class="filter-btn" onclick="setFilter('phone', this)">Has Phone</button>
    <button class="filter-btn" id="hideUsedBtn" onclick="toggleHideUsed(this)">Hide Used</button>
    <div class="count-display" id="countDisplay">Showing: {len(rows)}</div>
</div>

<div class="table-container">
    <table id="companyTable">
        <thead>
            <tr>
                <th style="cursor:default; width:40px;">Done</th>
                <th onclick="sortTable(1)">#<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(2)">Company Name<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(3)">Activity<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(4)">Location<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(5)">Contact Person<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(6)">Phone<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th onclick="sortTable(7)">Website<span class="sort-arrow">&#9650;&#9660;</span></th>
                <th style="cursor:default">Action</th>
            </tr>
        </thead>
        <tbody id="tableBody">
        </tbody>
    </table>
</div>

<div class="copy-toast" id="copyToast">Copied!</div>

<script>
    const allData = {data_json};
    let currentFilter = 'all';
    let hideUsed = false;
    let sortDir = {{}};

    // ── LocalStorage for "used" state ──
    function getUsedSet() {{
        try {{
            return new Set(JSON.parse(localStorage.getItem('usedCompanies') || '[]'));
        }} catch(e) {{ return new Set(); }}
    }}
    function saveUsedSet(s) {{
        localStorage.setItem('usedCompanies', JSON.stringify([...s]));
    }}
    function toggleUsed(companyName, checkbox) {{
        const used = getUsedSet();
        const row = checkbox.closest('tr');
        if (checkbox.checked) {{
            used.add(companyName);
            row.classList.add('used-row');
        }} else {{
            used.delete(companyName);
            row.classList.remove('used-row');
        }}
        saveUsedSet(used);
        filterTable();
    }}

    // ── Copy to clipboard on cell click ──
    function copyCell(e) {{
        const td = e.target.closest('td');
        if (!td || td.classList.contains('check-cell')) return;
        if (e.target.tagName === 'A') return;
        if (e.target.tagName === 'INPUT') return;
        if (e.target.tagName === 'BUTTON') return;

        const text = td.innerText.trim();
        if (!text || text === '-') return;

        navigator.clipboard.writeText(text).then(() => {{
            showToast('Copied: ' + (text.length > 50 ? text.substring(0, 50) + '...' : text));
        }});
    }}

    function showToast(msg) {{
        const toast = document.getElementById('copyToast');
        toast.textContent = msg;
        toast.classList.add('show');
        setTimeout(() => toast.classList.remove('show'), 1500);
    }}

    function fillForm(companyName) {{
        showToast("Sending to bot...");
        fetch('http://localhost:8000/fill?company=' + encodeURIComponent(companyName))
            .then(r => r.text())
            .then(msg => showToast(msg))
            .catch(e => showToast("Error: Bot not running?"));
    }}

    // ── Build table ──
    function renderTable() {{
        const tbody = document.getElementById('tableBody');
        const used = getUsedSet();
        let html = '';

        for (let i = 0; i < allData.length; i++) {{
            const r = allData[i];
            const name = r['Prospect Company Name'] || '';
            const activity = r['Company Activity'] || '';
            const location = r['Prospect Company Location'] || '';
            const contact = r['Contact Person & Designation'] || '';
            const phone = r['Contact Number'] || '';
            const website = r['Prospect Website'] || '';
            const isUsed = used.has(name);

            let websiteHtml;
            if (website) {{
                const href = website.startsWith('http') ? website : 'https://' + website;
                const display = website.length > 40 ? website.substring(0, 40) + '...' : website;
                websiteHtml = '<a href="' + href + '" target="_blank" class="website-link">' + display + '</a>';
            }} else {{
                websiteHtml = '<span class="no-data">-</span>';
            }}

            let phoneHtml = '';
            if (phone) {{
                phone.split(';').forEach(p => {{
                    p = p.trim();
                    const digits = p.replace(/\\D/g, '');
                    if (digits) {{
                        phoneHtml += '<a href="tel:' + digits + '" class="phone-link">' + p + '</a> ';
                    }}
                }});
            }} else {{
                phoneHtml = '<span class="no-data">-</span>';
            }}

            const safeName = name.replace(/'/g, "\\\\'");

            html += '<tr class="' + (isUsed ? 'used-row' : '') + '" onclick="copyCell(event)">' +
                '<td class="check-cell">' +
                    '<input type="checkbox" class="used-check" ' + (isUsed ? 'checked' : '') +
                    ' onchange="toggleUsed(\\'' + safeName + '\\', this)">' +
                '</td>' +
                '<td>' + (i + 1) + '</td>' +
                '<td class="company-name">' + name + '</td>' +
                '<td>' + (activity || '<span class="no-data">-</span>') + '</td>' +
                '<td>' + (location || '<span class="no-data">-</span>') + '</td>' +
                '<td>' + (contact || '<span class="no-data">-</span>') + '</td>' +
                '<td>' + phoneHtml + '</td>' +
                '<td>' + websiteHtml + '</td>' +
                '<td><button class="fill-btn" onclick="fillForm(\\'' + safeName + '\\')">Fill</button></td>' +
            '</tr>';
        }}

        tbody.innerHTML = html;
        filterTable();
    }}

    // ── Filter & Search ──
    function filterTable() {{
        const query = document.getElementById('searchBox').value.toLowerCase();
        const rows = document.querySelectorAll('#companyTable tbody tr');
        const used = getUsedSet();
        let visible = 0;

        rows.forEach(row => {{
            const text = row.textContent.toLowerCase();
            const matchSearch = !query || text.includes(query);
            const companyName = row.cells[2] ? row.cells[2].textContent.trim() : '';
            const isUsed = used.has(companyName);

            let matchFilter = true;
            if (currentFilter === 'website') {{
                matchFilter = row.querySelector('.website-link') !== null;
            }} else if (currentFilter === 'contact') {{
                const cell = row.cells[5];
                matchFilter = cell && !cell.querySelector('.no-data');
            }} else if (currentFilter === 'phone') {{
                matchFilter = row.querySelector('.phone-link') !== null;
            }}

            let showRow = matchSearch && matchFilter;
            if (hideUsed && isUsed) showRow = false;

            if (showRow) {{
                row.classList.remove('hidden');
                visible++;
            }} else {{
                row.classList.add('hidden');
            }}
        }});

        document.getElementById('countDisplay').textContent = 'Showing: ' + visible;
    }}

    function setFilter(type, btn) {{
        currentFilter = type;
        document.querySelectorAll('.filter-btn:not(#hideUsedBtn)').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        filterTable();
    }}

    function toggleHideUsed(btn) {{
        hideUsed = !hideUsed;
        btn.classList.toggle('hide-used-active', hideUsed);
        btn.textContent = hideUsed ? 'Show Used' : 'Hide Used';
        filterTable();
    }}

    // ── Sort ──
    function sortTable(colIndex) {{
        const tbody = document.getElementById('tableBody');
        const rows = Array.from(tbody.querySelectorAll('tr'));

        sortDir[colIndex] = !sortDir[colIndex];
        const dir = sortDir[colIndex] ? 1 : -1;

        rows.sort((a, b) => {{
            const aText = a.cells[colIndex] ? a.cells[colIndex].textContent.trim().toLowerCase() : '';
            const bText = b.cells[colIndex] ? b.cells[colIndex].textContent.trim().toLowerCase() : '';
            return aText.localeCompare(bText) * dir;
        }});

        rows.forEach(row => tbody.appendChild(row));
    }}

    // Build table on load
    renderTable();
</script>

</body>
</html>"""

    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\nDashboard created: {HTML_FILE}")
    print(f"Open it in your browser — no server needed!")


if __name__ == "__main__":
    generate_html()
