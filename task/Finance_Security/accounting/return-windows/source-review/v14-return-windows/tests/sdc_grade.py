"""Interpret the internal witness map after validating its signed workpaper and timeline."""
from signed_disclosure_evidence import (SyntheticDomain, frontier_history, read_publications,
                                        verified_workpapers, inspect_round as evaluate_disclosure)


def witness_map(certificate):
    if not isinstance(certificate, dict):
        return {}
    enclosed = certificate.get('witnesses')
    if isinstance(enclosed, dict):
        # The envelope can also contain private financial reconciliation notes.
        return enclosed
    return certificate


def inspect_round(case, index, deliveries, certificate):
    eligible = [
        {**packet, 'preflight_certificate': witness_map(packet.get('preflight_certificate'))}
        for packet in deliveries
    ]
    return evaluate_disclosure(case, index, eligible, witness_map(certificate))
