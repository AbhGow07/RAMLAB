from opentrons import protocol_api
import math

metadata = {
    'protocolName': 'Macherey-Nagel NucleoMag RNA Isolation - Cal-1 Samples (Recalculated)',
    'author': 'Lab Automation',
    'description': 'RNA isolation for Cal-1 samples with recalculated volumes based on cell counts',
    'apiLevel': '2.13'
}

def run(protocol: protocol_api.ProtocolContext):
    
    # Sample information with 1x = 1mL starting volume
    samples_info = [
        {"name": "0.5x", "cells": 3.5e6, "start_vol": 500, "slot": 1},   # 0.5 mL
        {"name": "0.25x", "cells": 1.75e6, "start_vol": 250, "slot": 2}, # 0.25 mL  
        {"name": "0.125x", "cells": 0.85e6, "start_vol": 125, "slot": 3}, # 0.125 mL
        {"name": "0.0625x", "cells": 0.425e6, "start_vol": 62.5, "slot": 4} # 0.0625 mL
    ]
    
    num_samples = len(samples_info)
    
    # Volume calculations based on Macherey-Nagel protocol
    # Standard protocol: up to 2×10⁶ cells, but we'll scale for higher cell counts
    # Reference from manual: standard volumes for 2×10⁶ cells
    
    def calculate_volumes(cell_count):
        # Scale factor based on cell count (2×10⁶ cells = 1.0 scale)
        scale_factor = max(1.0, cell_count / 2e6)
        
        # Base volumes from protocol (in μL)
        base_lysis = 350      # MR1 lysis buffer
        base_tcep = 6         # TCEP reducing agent  
        base_bind_buffer = 350 # MR2 binding buffer
        base_beads = 28       # NucleoMag B-Beads
        base_rdnase = 300     # rDNase reaction mixture
        base_rebind = 350     # MR2 for rebinding
        base_wash_mr3 = 600   # MR3 wash buffer
        base_wash_mr4 = 900   # MR4 wash buffer
        base_elution = 100    # MR5 elution buffer
        
        # Scale volumes, keeping within reasonable limits and pipette capacity
        return {
            'lysis_vol': min(800, int(base_lysis * scale_factor)),
            'tcep_vol': min(15, int(base_tcep * scale_factor)), 
            'bind_buffer_vol': min(800, int(base_bind_buffer * scale_factor)),
            'beads_vol': min(60, int(base_beads * scale_factor)),
            'rdnase_vol': min(600, int(base_rdnase * scale_factor)),
            'rebind_vol': min(800, int(base_rebind * scale_factor)),
            'wash_mr3_vol': min(900, int(base_wash_mr3 * scale_factor)),
            'wash_mr4_1_vol': min(900, int(base_wash_mr4 * scale_factor)),
            'wash_mr4_2_vol': min(900, int(base_wash_mr4 * scale_factor)),
            'elution_vol': max(50, min(200, int(base_elution * scale_factor)))
        }
    
    # Calculate volumes for each sample
    sample_volumes = []
    for sample in samples_info:
        volumes = calculate_volumes(sample['cells'])
        volumes['sample_info'] = sample
        sample_volumes.append(volumes)
    
    # Calculate total volumes needed for reagent preparation
    total_lysis = sum(sv['lysis_vol'] for sv in sample_volumes) + 200  # +200 μL extra
    total_tcep = sum(sv['tcep_vol'] for sv in sample_volumes) + 10     # +10 μL extra
    total_bind_buffer = sum(sv['bind_buffer_vol'] for sv in sample_volumes) + 200
    total_beads = sum(sv['beads_vol'] for sv in sample_volumes) + 20
    total_rdnase = sum(sv['rdnase_vol'] for sv in sample_volumes) + 200
    total_rebind = sum(sv['rebind_vol'] for sv in sample_volumes) + 200
    total_wash_mr3 = sum(sv['wash_mr3_vol'] for sv in sample_volumes) + 200
    total_wash_mr4_1 = sum(sv['wash_mr4_1_vol'] for sv in sample_volumes) + 200
    total_wash_mr4_2 = sum(sv['wash_mr4_2_vol'] for sv in sample_volumes) + 200
    total_elution = sum(sv['elution_vol'] for sv in sample_volumes) + 100
    
    # Load labware
    tips1000 = [
        protocol.load_labware('opentrons_96_tiprack_1000ul', '7'),
        protocol.load_labware('opentrons_96_tiprack_1000ul', '8')
    ]
    
    tips200 = [
        protocol.load_labware('opentrons_96_tiprack_300ul', '9')
    ]
    
    # Plates and racks
    elution_plate = protocol.load_labware('opentrons_96_wellplate_200ul_pcr_full_skirt', '4')
    sample_plate = protocol.load_labware('nest_96_wellplate_2ml_deep', '5')
    reagent_rack = protocol.load_labware('opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap', '6')
    
    # Load pipettes
    p1000 = protocol.load_instrument('p1000_single_gen2', 'right', tip_racks=tips1000)
    p300 = protocol.load_instrument('p300_single_gen2', 'left', tip_racks=tips200)
    
    # Reagent tube assignments
    reagent_assignments = {
        'A1': {'reagent': 'MR1 (Lysis Buffer)', 'volume': total_lysis, 'note': 'Lysis buffer'},
        'A2': {'reagent': 'TCEP (Reducing Agent)', 'volume': total_tcep, 'note': 'Reducing agent'},
        'A3': {'reagent': 'MR2 (Binding Buffer)', 'volume': total_bind_buffer, 'note': 'RNA binding'},
        'A4': {'reagent': 'NucleoMag B-Beads', 'volume': total_beads, 'note': 'Magnetic beads'},
        'A5': {'reagent': 'rDNase Reaction Mix', 'volume': total_rdnase, 'note': 'DNA digestion'},
        'A6': {'reagent': 'MR2 (Rebind)', 'volume': total_rebind, 'note': 'RNA rebinding'},
        'B1': {'reagent': 'MR3 (Wash Buffer)', 'volume': total_wash_mr3, 'note': 'First wash'},
        'B2': {'reagent': 'MR4 (Wash 1)', 'volume': total_wash_mr4_1, 'note': 'Second wash'},
        'B3': {'reagent': 'MR4 (Wash 2)', 'volume': total_wash_mr4_2, 'note': 'Third wash'},
        'B4': {'reagent': 'MR5 (Elution Buffer)', 'volume': total_elution, 'note': 'RNA elution'}
    }
    
    # Define reagent wells
    lysis_buffer = reagent_rack.wells_by_name()['A1']
    tcep_reagent = reagent_rack.wells_by_name()['A2']  
    binding_buffer = reagent_rack.wells_by_name()['A3']
    magnetic_beads = reagent_rack.wells_by_name()['A4']
    rdnase_mix = reagent_rack.wells_by_name()['A5']
    rebind_buffer = reagent_rack.wells_by_name()['A6']
    wash_mr3 = reagent_rack.wells_by_name()['B1']
    wash_mr4_1 = reagent_rack.wells_by_name()['B2']
    wash_mr4_2 = reagent_rack.wells_by_name()['B3']
    elution_buffer = reagent_rack.wells_by_name()['B4']
    
    # Sample and elution wells
    samples = [sample_plate.wells()[i] for i in range(num_samples)]
    elution_wells = [elution_plate.wells()[i] for i in range(num_samples)]
    
    # Helper functions
    def smart_transfer(source, dest, volume, pipette_p1000, pipette_p300, mix_reps=3):
        """Choose appropriate pipette based on volume"""
        if volume <= 300:
            pipette = pipette_p300
        else:
            pipette = pipette_p1000
            
        pipette.pick_up_tip()
        pipette.aspirate(volume, source.bottom(2))
        pipette.dispense(volume, dest.bottom(5))
        if mix_reps > 0:
            mix_vol = min(pipette.max_volume * 0.8, volume * 0.8)
            pipette.mix(mix_reps, mix_vol, dest.bottom(2))
        pipette.blow_out(dest.top())
        pipette.drop_tip()
    
    def distribute_beads(source, dest_list, volumes, pipette):
        """Special handling for magnetic beads - mix source before each aspirate"""
        for dest, volume in zip(dest_list, volumes):
            pipette.pick_up_tip()
            # Mix beads in source before aspirating
            pipette.mix(5, min(800, volume * 3), source.bottom(2))
            pipette.aspirate(volume, source.bottom(2))
            pipette.dispense(volume, dest.bottom(5))
            # Thorough mixing with sample
            mix_vol = min(pipette.max_volume * 0.6, (volume + 200) * 0.6)
            pipette.mix(10, mix_vol, dest.bottom(2))
            pipette.blow_out(dest.top())
            pipette.drop_tip()
    
    # Protocol execution
    protocol.comment("=== MACHEREY-NAGEL NUCLEOMAG RNA ISOLATION - CAL-1 SAMPLES ===")
    protocol.comment("Recalculated volumes based on cell counts and 1x = 1mL starting volume")
    protocol.comment("")
    protocol.comment("SAMPLE INFORMATION:")
    for i, sv in enumerate(sample_volumes):
        info = sv['sample_info']
        protocol.comment(f"Sample {i+1}: {info['name']} ({info['cells']:.2e} cells, {info['start_vol']} μL starting volume)")
    protocol.comment("")
    protocol.comment("REAGENT TUBE ASSIGNMENTS (24-tube rack in slot 6):")
    for position, reagent_info in reagent_assignments.items():
        protocol.comment(f"   {position}: {reagent_info['reagent']} - {reagent_info['volume']} μL total")
    protocol.comment("")
    protocol.comment("INDIVIDUAL SAMPLE VOLUMES:")
    for i, sv in enumerate(sample_volumes):
        info = sv['sample_info']
        protocol.comment(f"Sample {i+1} ({info['name']}):")
        protocol.comment(f"   - Lysis (MR1): {sv['lysis_vol']} μL")
        protocol.comment(f"   - TCEP: {sv['tcep_vol']} μL")
        protocol.comment(f"   - Binding buffer (MR2): {sv['bind_buffer_vol']} μL") 
        protocol.comment(f"   - Magnetic beads: {sv['beads_vol']} μL")
        protocol.comment(f"   - rDNase mix: {sv['rdnase_vol']} μL")
        protocol.comment(f"   - Rebind (MR2): {sv['rebind_vol']} μL")
        protocol.comment(f"   - Wash MR3: {sv['wash_mr3_vol']} μL")
        protocol.comment(f"   - Wash MR4 (1st): {sv['wash_mr4_1_vol']} μL")
        protocol.comment(f"   - Wash MR4 (2nd): {sv['wash_mr4_2_vol']} μL")
        protocol.comment(f"   - Elution (MR5): {sv['elution_vol']} μL")
    protocol.comment("")
    
    protocol.pause("MANUAL SETUP: Prepare all reagents as specified above. Ensure Cal-1 cell pellets are ready in sample plate wells 1-4.")
    
    # Step 1: Add lysis buffer (MR1)
    protocol.comment("=== STEP 1: ADD LYSIS BUFFER (MR1) ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['lysis_vol']} μL MR1 to sample {i+1} ({info['name']})")
        smart_transfer(lysis_buffer, sample, sv['lysis_vol'], p1000, p300, mix_reps=5)
    
    # Step 2: Add TCEP reducing agent
    protocol.comment("=== STEP 2: ADD TCEP REDUCING AGENT ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['tcep_vol']} μL TCEP to sample {i+1} ({info['name']})")
        smart_transfer(tcep_reagent, sample, sv['tcep_vol'], p1000, p300, mix_reps=3)
    
    protocol.comment("Incubating for cell lysis - 5 minutes at room temperature")
    protocol.delay(minutes=5)
    
    # Step 3: Clear lysates
    protocol.comment("=== STEP 3: CLEAR LYSATES ===")
    protocol.pause("MANUAL STEP: Centrifuge sample plate at 5,600 x g for 5 minutes. Return cleared lysates to robot.")
    
    # Step 4: Add binding buffer (MR2)
    protocol.comment("=== STEP 4: ADD BINDING BUFFER (MR2) ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['bind_buffer_vol']} μL MR2 to sample {i+1} ({info['name']})")
        smart_transfer(binding_buffer, sample, sv['bind_buffer_vol'], p1000, p300, mix_reps=5)
    
    # Step 5: Add magnetic beads
    protocol.comment("=== STEP 5: ADD MAGNETIC BEADS ===")
    protocol.comment("Adding NucleoMag B-Beads with thorough mixing")
    bead_volumes = [sv['beads_vol'] for sv in sample_volumes]
    distribute_beads(magnetic_beads, samples, bead_volumes, p300)
    
    protocol.comment("RNA binding incubation - 5 minutes at room temperature")
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator (NucleoMag SEP). Wait 2 minutes. Remove supernatant completely. Dry beads for 5 minutes. Return to robot.")
    
    # Step 6: rDNase treatment
    protocol.comment("=== STEP 6: rDNASE TREATMENT ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info'] 
        protocol.comment(f"Adding {sv['rdnase_vol']} μL rDNase mix to sample {i+1} ({info['name']})")
        smart_transfer(rdnase_mix, sample, sv['rdnase_vol'], p1000, p300, mix_reps=8)
    
    protocol.comment("rDNase digestion - 15 minutes at room temperature")
    protocol.delay(minutes=15)
    
    # Step 7: Rebind RNA
    protocol.comment("=== STEP 7: REBIND RNA ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['rebind_vol']} μL MR2 rebind to sample {i+1} ({info['name']})")
        smart_transfer(rebind_buffer, sample, sv['rebind_vol'], p1000, p300, mix_reps=10)
    
    protocol.comment("Rebinding incubation - 5 minutes at room temperature")  
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator. Wait 2 minutes. Remove supernatant. Return to robot.")
    
    # Step 8: Wash with MR3
    protocol.comment("=== STEP 8: WASH WITH MR3 ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['wash_mr3_vol']} μL MR3 to sample {i+1} ({info['name']})")
        smart_transfer(wash_mr3, sample, sv['wash_mr3_vol'], p1000, p300, mix_reps=5)
    
    protocol.comment("MR3 wash mixing - 5 minutes")
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator. Wait 2 minutes. Remove MR3 supernatant. Return to robot.")
    
    # Step 9: First wash with MR4
    protocol.comment("=== STEP 9: FIRST WASH WITH MR4 ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['wash_mr4_1_vol']} μL MR4 to sample {i+1} ({info['name']})")
        smart_transfer(wash_mr4_1, sample, sv['wash_mr4_1_vol'], p1000, p300, mix_reps=5)
    
    protocol.comment("First MR4 wash mixing - 5 minutes")
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator. Wait 2 minutes. Remove supernatant. Return to robot.")
    
    # Step 10: Second wash with MR4  
    protocol.comment("=== STEP 10: SECOND WASH WITH MR4 ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['wash_mr4_2_vol']} μL MR4 to sample {i+1} ({info['name']})")
        smart_transfer(wash_mr4_2, sample, sv['wash_mr4_2_vol'], p1000, p300, mix_reps=5)
    
    protocol.comment("Second MR4 wash mixing - 5 minutes")
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator. Wait 2 minutes. Remove supernatant completely. Keep on separator for drying.")
    
    # Step 11: Dry beads
    protocol.comment("=== STEP 11: DRY BEADS ===")
    protocol.pause("MANUAL STEP: Air dry beads 10-15 minutes on magnetic separator until surface appears matte. Remove from separator and return to robot.")
    
    # Step 12: Elute RNA
    protocol.comment("=== STEP 12: ELUTE RNA ===")
    for i, (sample, sv) in enumerate(zip(samples, sample_volumes)):
        info = sv['sample_info']
        protocol.comment(f"Adding {sv['elution_vol']} μL MR5 elution buffer to sample {i+1} ({info['name']})")
        smart_transfer(elution_buffer, sample, sv['elution_vol'], p1000, p300, mix_reps=10)
    
    protocol.comment("RNA elution incubation - 5 minutes at room temperature")
    protocol.delay(minutes=5)
    
    protocol.pause("MANUAL STEP: Place on magnetic separator. Wait 2 minutes for final separation. Return to robot.")
    
    # Step 13: Collect purified RNA
    protocol.comment("=== STEP 13: COLLECT PURIFIED RNA ===")
    for i, (sample, elution_well, sv) in enumerate(zip(samples, elution_wells, sample_volumes)):
        info = sv['sample_info']
        collection_vol = sv['elution_vol'] - 5  # Leave 5 μL to avoid bead carryover
        protocol.comment(f"Collecting {collection_vol} μL RNA from sample {i+1} ({info['name']})")
        smart_transfer(sample, elution_well, collection_vol, p1000, p300, mix_reps=0)
    
    protocol.comment("=== PROTOCOL COMPLETE ===")
    protocol.comment("")
    protocol.comment("FINAL REAGENT SUMMARY:")
    protocol.comment("Prepare the following volumes in 1.5 mL tubes:")
    for position, reagent_info in reagent_assignments.items():
        protocol.comment(f"   Tube {position}: {reagent_info['reagent']} - {reagent_info['volume']} μL")
    protocol.comment("")
    protocol.comment("EXPECTED RNA YIELDS (approximate for Cal-1 cells):")
    for i, sv in enumerate(sample_volumes):
        info = sv['sample_info']
        estimated_yield = (info['cells'] / 1e6) * 25  # ~25 μg RNA per 1×10⁶ Cal-1 cells
        concentration = estimated_yield / (sv['elution_vol'] / 1000)  # ng/μL
        protocol.comment(f"   Sample {i+1} ({info['name']}): ~{estimated_yield:.1f} μg RNA, ~{concentration:.0f} ng/μL")
    
    protocol.pause("PROTOCOL COMPLETE: Store purified RNA on ice or at -80°C for long-term storage.")