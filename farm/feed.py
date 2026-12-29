"""Post signed movements once, valuing withdrawals at the preceding moving average."""
from collections import defaultdict
from decimal import Decimal

from .units import paise, rounded

STORE = "FARM_FEED"


def quantity(value, *, allow_zero=False):
    kg = Decimal(str(value))
    if not kg.is_finite() or kg < 0 or (kg == 0 and not allow_zero):
        raise ValueError("Invalid feed quantity or cost")
    return kg


class Stock:
    def __init__(self, ledger):
        self.ledger = ledger
        self.balance = defaultdict(lambda: (Decimal(0), 0))
        self.step = 0
        self.sources = set()

    def move(self, source, item, kind, kg, value=None, *, day=None, **links):
        if (source, item) in self.sources:
            raise ValueError("Duplicate feed movement")
        self.sources.add((source, item))
        mass, amount = self.balance[item]
        if mass + kg < 0:
            raise ValueError(f"Insufficient stock of {item}")
        if value is None:
            if not mass:
                raise ValueError("No cost basis for stock adjustment")
            value = rounded(amount * kg / mass)
        self.step += 1
        self.ledger.post("feed_move", ["source_id", "item"], source_id=source, item=item,
                         store_id=STORE, step=self.step, day=day, kind=kind, kg=kg,
                         value_paise=value, **links)
        if kind == "issue":
            # Only the supplied synthetic direct-issue adapters call Stock.move.
            self.ledger.post("issue_evidence", ["source_id","item"], source_id=source,
                             item=item, basis="simulated_direct")
        self.balance[item] = mass + kg, amount + value
        return value

    def receive(self, receipt):
        unit, item, source = receipt["unit"], receipt["item"], receipt["id"]
        if unit not in ("kg", "t"):
            raise ValueError("Feed receipt must be in kg or metric tonnes")
        qty = quantity(receipt["quantity"])
        rate = quantity(receipt["landed_inr_per_kg"], allow_zero=True)
        self.ledger.post("feed_purchase", ["source_id"], source_id=source, item=item,
                         supplier=receipt.get("supplier"), lot=receipt.get("lot"),
                         quantity=qty, unit=unit, landed_inr_per_kg=rate)
        kg = qty * (1000 if unit == "t" else 1)
        # Receipts precede the mill batch. The fixture supplies no exact receipt date.
        self.move(source, item, "receipt", kg, rounded(kg * rate * 100),
                  day=receipt.get("day"), purchase_id=source)

    def mill(self, batch):
        source, day = batch["id"], batch["day"]
        inputs = {k: quantity(v) for k, v in batch["inputs_kg"].items()}
        output = quantity(batch["output_kg"])
        loss = quantity(batch["recorded_loss_kg"], allow_zero=True)
        if sum(inputs.values()) != output + loss or batch["output_item"] in inputs:
            raise ValueError("Mill mass or output item inconsistent")
        value = paise(batch["conversion_inr"])
        self.ledger.post("mill_batch", ["source_id"], source_id=source, day=day,
                         formula_version=batch["formula_version"], output_item=batch["output_item"],
                         output_kg=output, loss_kg=loss, conversion_paise=value)
        for item, kg in sorted(inputs.items()):
            value -= self.move(source, item, "mill_input", -kg, batch_id=source, day=day)
        self.move(source, batch["output_item"], "mill_output", output, value, batch_id=source, day=day)

    def count(self, count, day):
        source, item = count["id"], count["item"]
        book, _ = self.balance[item]
        observed = quantity(count["kg"], allow_zero=True)
        reason = count.get("correction_reason")
        correction = None
        if reason is not None and not reason.strip():
            raise ValueError("Correction requires a reason")
        if reason and observed != book:
            correction = f"correct:{source}"
            self.move(correction, item, "count_adjustment", observed - book, day=day)
        self.ledger.post("feed_count", ["source_id"], source_id=source, item=item, store_id=STORE,
                         day=day, book_kg=book, observed_kg=observed, correction_id=correction, reason=reason)


def process_feed(ledger, case, days, birds):
    if case["opening"]["feed_and_ingredients_kg"] != 0:
        raise ValueError("Opening feed requires item quantities and values")
    stock = Stock(ledger)
    for receipt in case["feed_receipts_before_mill_run"]:
        stock.receive(receipt)
    batch = case["mill_run"]
    if batch["day"] > days[0]:
        raise ValueError("Mill output unavailable at first issue")
    stock.mill(batch)
    issues = defaultdict(int)
    for issue in sorted(case["feed_issues"], key=lambda i: (i["day"], i["id"])):
        day, shed, flock = issue["day"], issue["shed"], issue["flock"]
        if shed not in birds or flock != case["opening"]["flock"] or not issue["kg"]:
            raise ValueError("Invalid feed destination or missing quantities")
        for item, weight in sorted(issue["kg"].items()):
            if item in batch["inputs_kg"]:
                raise ValueError("Cannot issue mill ingredients directly to the flock")
            issues[day, shed] -= stock.move(issue["id"], item, "issue", -quantity(weight),
                                            day=day, shed=shed, flock=flock)
    if set(issues) != {(d, s) for d in days for s in birds}:
        raise ValueError("Missing shed feed issue")
    for count in case.get("closing_feed_counts", []):
        stock.count(count, days[-1])
    return issues
