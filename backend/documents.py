"""Synthetic source documents and printable investigation summaries."""
import textwrap
import pymupdf


def pdf_bytes(title, lines, *, case_ref="CG-1042", synthetic=True):
    """Render a selectable, paginated PDF with a repeated source header."""
    pdf = pymupdf.open()
    def ascii_text(s):
        return str(s).replace("₹","INR ").replace("’","'").replace("—"," - ").replace("→"," to ")
    page = None
    y = 900
    for paragraph in lines:
        for line in textwrap.wrap(ascii_text(paragraph), width=88, break_long_words=True) or [""]:
            if y > 746:
                page = pdf.new_page(width=595,height=842)
                page.draw_rect((0,0,595,7),color=None,fill=(.04,.35,.29))
                page.insert_text((43,43),"CREDITGUARD  /  "+("FICTIONAL RECONSTRUCTION" if synthetic else "INVESTIGATION"),fontsize=9,color=(.04,.34,.28))
                page.insert_text((43,82),ascii_text(title)[:66],fontsize=18,fontname="hebo",color=(.08,.13,.12))
                page.draw_line((43,99),(552,99),color=(.79,.83,.81),width=.6)
                page.insert_text((43,805),f"{ascii_text(case_ref)}    |    Page {len(pdf)}",fontsize=9,color=(.35,.39,.37))
                y=127
            page.insert_text((43,y),line,fontsize=10,color=(.12,.17,.15))
            y+=16
    data=pdf.tobytes(deflate=True)
    pdf.close()
    return data


def demo_sources():
    def report(day, included):
        lines = ["Borrower: Aarav Sharma","Bureau: CIBIL","Report date: "+day,
                 "Coverage: All accounts","Total accounts: "+str(1+int(included)),"",
                 "Lender: Marigold Housing","Account number: XX7035","Account type: Home loan",
                 "Ownership: Individual","Date opened: 2021-01-15","Sanctioned amount: INR 1200000",
                 "Current balance: INR 875000","Amount overdue: INR 0","Account status: Active"]
        if included:
            lines+=["","Lender: Saffron Finance","Account number: XX4821","Account type: Personal loan",
                    "Ownership: Individual","Date opened: 2023-02-06","Sanctioned amount: INR 18000",
                    "Current balance: INR 1968","Amount overdue: INR 1968","Account status: Active"]
        return pdf_bytes("Consumer credit report",lines)
    return [
        ("01-initial-credit-report.pdf",report("2025-01-10",True)),
        ("02-customer-complaint.pdf",pdf_bytes("Customer complaint",["Document date: 2025-01-12","Borrower: Aarav Sharma","I do not recognise the Saffron Finance personal loan ending XX4821.","Please investigate the INR 1,968 outstanding and overdue balance."])),
        ("03-lender-confirmation.pdf",pdf_bytes("Lender confirmation",["Document date: 2025-01-22","Borrower: Aarav Sharma","Bureau: CIBIL","Subject: Disputed personal loan","We confirm account XX4821 was incorrectly linked and will be removed from CIBIL.","Saffron Finance - fictional lender operations"])),
        ("04-incomplete-correction.pdf",report("2025-02-10",True)),
        ("05-verified-correction.pdf",report("2025-03-10",False)),
        ("06-recurring-entry.pdf",report("2025-04-10",True)),
    ]

