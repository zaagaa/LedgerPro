"""A receipt as commands for the bill printer, and sending them to a printer of this computer.

Used by LedgerPro itself and by the print agent. No Django here.
"""

import base64


class PrinterNotOpened(Exception):
    """Nothing was sent to the printer yet, so another way of printing may be tried."""


def print_picture(printer, data):
    """A bill in one of the new designs: 1 bit per dot, 1 is black."""
    row = int(data["image_width"]) // 8
    dots = base64.b64decode(data["image"])
    if not dots or len(dots) != row * int(data["image_height"]):
        raise ValueError("The picture of the bill is damaged")

    printer._raw(b'\x1b@')
    # In strips, because small printers cannot hold a whole bill
    for start in range(0, len(dots), row * 128):
        strip = dots[start : start + row * 128]
        height = len(strip) // row
        printer._raw(b'\x1dv0\x00' + row.to_bytes(2, 'little') + height.to_bytes(2, 'little') + strip)


def write_receipt(printer, data):
    """Text with marks such as **H1**, or the picture of a bill in one of the new designs."""
    raw_text = data.get("print_text", "")
    if data.get("open_drawer", True):  # not for a sample bill
        printer._raw(b'\x1b\x70\x00\x19\xfa')  # Open drawer
    printer._raw(b'\n')  # Trigger flush

    printer.set(bold=False, underline=0, width=1, height=1)
    printer.set(align='center')
    if data.get("image"):
        print_picture(printer, data)
        raw_text = ""
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        width = 1
        height = 1
        bold = False
        use_small = False
        printer.set(font='a')
        tall = "**TALL**" in line
        black = "**BLACK**" in line
        line = line.replace("**TALL**", "").replace("**BLACK**", "")

        if "**LEFT**" in line:
            printer.set(align='left')
            line = line.replace("**LEFT**", "")
        if "**CENTER**" in line:
            printer.set(align='center')
            line = line.replace("**CENTER**", "")

        if "**QR**" in line:
            qr_data = line.replace("**QR**", "").strip()
            if qr_data:
                printer.qr(qr_data, size=6, model=2)
            continue

        if "**H1**" in line:
            width, height, bold = 2, 2, True
            line = line.replace("**H1**", "")
        elif "**H2**" in line:
            width, height, bold = 2, 1, True
            line = line.replace("**H2**", "")
        elif "**H3**" in line:
            width, height, bold = 1, 1, True
            line = line.replace("**H3**", "")
        elif "**H4**" in line:
            width, height, bold = 1, 1, False
            line = line.replace("**H4**", "")
        elif "**SMALL**" in line:
            use_small = True
            line = line.replace("**SMALL**", "")

        # ESC/POS text formatting
        if use_small:
            printer.set(font='b')
        elif width == 2 and height == 2:
            printer._raw(b'\x1d!\x11')
        elif width == 2 and height == 1:
            printer._raw(b'\x1d!\x10')
        elif width == 1 and height == 2:
            printer._raw(b'\x1d!\x01')
        else:
            printer._raw(b'\x1d!\x01' if tall else b'\x1d!\x00')

        printer.set(bold=bold, underline=0)
        if black:  # white letters on a black line, over the whole width
            printer._raw(b'\x1dB\x01')
            line = line.ljust(48 // width)
        printer.text(line + "\n")
        if black:
            printer._raw(b'\x1dB\x00')

    printer.set(bold=False, underline=0, width=1, height=1)

    printer.cut()


def receipt_bytes(data):
    from escpos.printer import Dummy

    printer = Dummy()
    write_receipt(printer, data)
    return printer.output


def print_raw(printer_name, commands):
    """Straight to a printer of this computer. Without a name to the default printer, as always."""
    try:
        import win32print

        printer = win32print.OpenPrinter(printer_name or win32print.GetDefaultPrinter())
    except Exception as error:  # also when this is not Windows
        raise PrinterNotOpened(str(error)) from error
    try:
        try:
            win32print.StartDocPrinter(printer, 1, ("LedgerPro", None, "RAW"))
        except Exception as error:
            raise PrinterNotOpened(str(error)) from error
        try:
            win32print.StartPagePrinter(printer)
            while commands:
                written = win32print.WritePrinter(printer, commands)
                if not written:
                    raise OSError("The printer does not take the bill")
                commands = commands[written:]
            win32print.EndPagePrinter(printer)
        finally:
            win32print.EndDocPrinter(printer)
    finally:
        win32print.ClosePrinter(printer)
