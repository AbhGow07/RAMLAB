from opentrons import protocol_api
import json
import csv
from datetime import datetime

metadata = {
    'protocolName': '96-Well to 384-Well PCR Plate Transfer',
    'author': 'Abhay Gowda',
    'description': 'PRC cDNA',
    'apiLevel': '2.14'
}

def run(protocol: protocol_api.ProtocolContext):
    
    # Protocol parameters
    TRANSFER_VOLUME = 5.0  # μL per transfer
    PIPETTE_EXCESS = 2.0   # μL excess for reliable aspiration
    BATCH_SIZE = 3         # Wells per batch for 20μL pipette
    MIX_CYCLES = 3         # Number of mixing cycles
    
    protocol.comment("="*70)
    protocol.comment("ENHANCED 96-WELL TO 384-WELL PCR ASSAY PLATE TRANSFER")
    protocol.comment("Following Renn et al. 2015 JoVE Protocol with Improvements")
    protocol.comment(f"Protocol started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    protocol.comment("="*70)
    try:
        tips_200_1 = protocol.load_labware('opentrons_96_filtertiprack_200ul', 1)
        tips_200_2 = protocol.load_labware('opentrons_96_filtertiprack_200ul', 2)
        tips_20_1 = protocol.load_labware('opentrons_96_filtertiprack_20ul', 6)
        tips_20_2 = protocol.load_labware('opentrons_96_filtertiprack_20ul', 7)
        
        source_plate = protocol.load_labware('corning_96_wellplate_360ul_flat', 4)
        
        dest_plate = protocol.load_labware('corning_384_wellplate_112ul_flat', 5)
        
        protocol.comment("✓ All labware loaded successfully")
        
    except Exception as e:
        protocol.comment(f"✗ Error loading labware: {str(e)}")
        raise
    
    try:
        p300_multi = protocol.load_instrument('p300_multi_gen2', 'left', 
                                             tip_racks=[tips_200_1, tips_200_2])
        p20_single = protocol.load_instrument('p20_single_gen2', 'right',
                                             tip_racks=[tips_20_1, tips_20_2])
        
        protocol.comment("✓ All pipettes loaded successfully")
        
    except Exception as e:
        protocol.comment(f"✗ Error loading pipettes: {str(e)}")
        raise
    
    source_layout = {
        'A1': {'content': 'Target_1_PrPb', 'volume': 100, 'validated': False},
        'A2': {'content': 'Target_2_PrPb', 'volume': 100, 'validated': False},
        'A5': {'content': 'Target_1_PrPb', 'volume': 100, 'validated': False},
        'A6': {'content': 'Target_2_PrPb', 'volume': 100, 'validated': False},
        'A7': {'content': 'Target_3_PrPb', 'volume': 100, 'validated': False},
        'A8': {'content': 'Target_4_PrPb', 'volume': 100, 'validated': False},
        'A9': {'content': 'Target_5_PrPb', 'volume': 100, 'validated': False},
        'A10': {'content': 'Target_6_PrPb', 'volume': 100, 'validated': False},
        'A11': {'content': 'Target_7_PrPb', 'volume': 100, 'validated': False},
        'A12': {'content': 'Target_8_PrPb', 'volume': 100, 'validated': False},
        
        'B1': {'content': 'Target_3_PrPb', 'volume': 100, 'validated': False},
        'B2': {'content': 'Target_4_PrPb', 'volume': 100, 'validated': False},
        'B5': {'content': 'Target_3_PrPb', 'volume': 100, 'validated': False},
        'B6': {'content': 'Target_4_PrPb', 'volume': 100, 'validated': False},
        'B7': {'content': 'Target_9_PrPb', 'volume': 100, 'validated': False},
        'B8': {'content': 'Target_10_PrPb', 'volume': 100, 'validated': False},
        'B9': {'content': 'Target_11_PrPb', 'volume': 100, 'validated': False},
        'B10': {'content': 'Target_12_PrPb', 'volume': 100, 'validated': False},
        'B11': {'content': 'Target_13_PrPb', 'volume': 100, 'validated': False},
        'B12': {'content': 'Target_14_PrPb', 'volume': 100, 'validated': False},
    
        'C1': {'content': 'Target_5_PrPb', 'volume': 100, 'validated': False},
        'C2': {'content': 'Target_6_PrPb', 'volume': 100, 'validated': False},
        'C5': {'content': 'Target_5_PrPb', 'volume': 100, 'validated': False},
        'C6': {'content': 'Target_6_PrPb', 'volume': 100, 'validated': False},
        'C7': {'content': 'Target_15_PrPb', 'volume': 100, 'validated': False},
        'C8': {'content': 'Target_16_PrPb', 'volume': 100, 'validated': False},
        'C9': {'content': 'Target_17_PrPb', 'volume': 100, 'validated': False},
        
        'A3': {'content': 'NTC_1', 'volume': 50, 'validated': False},
        'A4': {'content': 'NTC_2', 'volume': 50, 'validated': False},
        'B3': {'content': 'NTC_3', 'volume': 50, 'validated': False},
        'B4': {'content': 'NTC_4', 'volume': 50, 'validated': False},
        'C3': {'content': 'NTC_5', 'volume': 50, 'validated': False},
        'C4': {'content': 'NTC_6', 'volume': 50, 'validated': False},
    }
    
    # =======================
    # DESTINATION MAPPING
    # =======================
    
    def get_384_well_destinations():
        """Map each target to its designated columns in 384-well plate with validation"""
        destinations = {}
        
        # STANDARDS SECTION (Columns 1-5) - Four-point standard curves
        for target_num in range(1, 6):  # Targets 1-5 get standard curves
            col_idx = target_num - 1  # Columns 1-5 (0-based: 0-4)
            destinations[f'Target_{target_num}_Standards'] = {
                'wells': [],
                'column': col_idx + 1,
                'purpose': 'standards',
                'expected_wells': 16
            }
            for row_idx in range(16):  # Rows A-P
                well = chr(ord('A') + row_idx) + str(col_idx + 1)
                destinations[f'Target_{target_num}_Standards']['wells'].append(well)
        
        # HKG CONTROLS (Columns 6-7) - GAPDH and UBC
        for hkg_name, col_num in [('GAPDH_HKG', 6), ('UBC_HKG', 7)]:
            destinations[hkg_name] = {
                'wells': [],
                'column': col_num,
                'purpose': 'housekeeping',
                'expected_wells': 16
            }
            for row_idx in range(16):  # Rows A-P
                well = chr(ord('A') + row_idx) + str(col_num)
                destinations[hkg_name]['wells'].append(well)
        
        # SAMPLE SECTIONS (Columns 8-24) - One column per target
        for target_num in range(1, 18):  # Targets 1-17
            col_idx = 7 + target_num - 1  # Columns 8-24 (0-based: 7-23)
            destinations[f'Target_{target_num}_Samples'] = {
                'wells': [],
                'column': col_idx + 1,
                'purpose': 'samples',
                'expected_wells': 16
            }
            for row_idx in range(16):  # Rows A-P
                well = chr(ord('A') + row_idx) + str(col_idx + 1)
                destinations[f'Target_{target_num}_Samples']['wells'].append(well)
        
        return destinations
    
    dest_mapping = get_384_well_destinations()
    
    total_dest_wells = sum(len(dest_info['wells']) for dest_info in dest_mapping.values())
    protocol.comment(f"✓ Destination mapping created: {len(dest_mapping)} targets, {total_dest_wells} total wells")
    
    # ===================
    # TRANSFER FUNCTION
    # ===================
    
    def transfer_5ul_primer_probe(source_well, dest_wells, content_name, transfer_log):
        """
        Enhanced transfer function with error handling and logging
        """
        protocol.comment(f"\n--- Transferring {content_name} from {source_well} ---")
        protocol.comment(f"    Destination: {len(dest_wells)} wells (5μL each)")
        
        if not dest_wells:
            protocol.comment("⚠ Warning: No destination wells specified")
            return False
        
        if source_well in source_layout:
            required_volume = len(dest_wells) * TRANSFER_VOLUME + PIPETTE_EXCESS
            available_volume = source_layout[source_well]['volume']
            
            if required_volume > available_volume:
                protocol.comment(f"⚠ Warning: Insufficient volume in {source_well}")
                protocol.comment(f"    Required: {required_volume}μL, Available: {available_volume}μL")
                return False
        
        # Process in batches
        batch_size = BATCH_SIZE
        successful_transfers = 0
        
        try:
            p20_single.pick_up_tip()
            
            for i in range(0, len(dest_wells), batch_size):
                batch = dest_wells[i:i + batch_size]
                
                # Calculate aspirate volume for this batch
                aspirate_vol = (len(batch) * TRANSFER_VOLUME) + PIPETTE_EXCESS
                
                protocol.comment(f"    Batch {i//batch_size + 1}: {len(batch)} wells, {aspirate_vol}μL total")
                
                p20_single.aspirate(aspirate_vol, source_plate[source_well].bottom(1))
                p20_single.mix(MIX_CYCLES, aspirate_vol * 0.8, source_plate[source_well].bottom(1))
                protocol.delay(seconds=1)
                
                # Dispense to each well in batch
                for well_idx, dest_well in enumerate(batch):
                    try:
                        p20_single.dispense(TRANSFER_VOLUME, dest_plate[dest_well].bottom(1))
                        p20_single.touch_tip(dest_plate[dest_well])
                        protocol.delay(seconds=0.3)
                        successful_transfers += 1
                        
                        # Log transfer
                        transfer_log.append({
                            'source_well': source_well,
                            'dest_well': dest_well,
                            'content': content_name,
                            'volume': TRANSFER_VOLUME,
                            'batch': i//batch_size + 1,
                            'timestamp': datetime.now().isoformat()
                        })
                        
                    except Exception as e:
                        protocol.comment(f"✗ Error transferring to {dest_well}: {str(e)}")
                
                # Blow out excess
                if i + batch_size < len(dest_wells):
                    p20_single.blow_out(source_plate[source_well].top())
                    p20_single.blow_out(source_plate[source_well].top())
                    p20_single.blow_out(source_plate[source_well].top())
            
            # Final blowout and drop tip
            p20_single.blow_out(source_plate[source_well].top())
            p20_single.blow_out(source_plate[source_well].top())
            p20_single.blow_out(source_plate[source_well].top())
            p20_single.drop_tip()
            
            # Update source volume tracking
            if source_well in source_layout:
                used_volume = successful_transfers * TRANSFER_VOLUME + PIPETTE_EXCESS
                source_layout[source_well]['volume'] -= used_volume
                source_layout[source_well]['validated'] = True
            
            protocol.comment(f"✓ Successfully transferred to {successful_transfers}/{len(dest_wells)} wells")
            return successful_transfers == len(dest_wells)
            
        except Exception as e:
            protocol.comment(f"✗ Critical error during transfer: {str(e)}")
            if p20_single.has_tip:
                p20_single.drop_tip()
            return False
    
    # ==============
    # MAIN TRANSFER
    # ==============
    
    # Initialize transfer log for downstream processing
    transfer_log = []
    successful_transfers = 0
    total_transfers = 0
    
    protocol.comment("\n" + "="*60)
    protocol.comment("STEP 1: TRANSFERRING STANDARD CURVE PRIMER/PROBES")
    protocol.comment("="*60)
    
    # Transfer primer/probes for standard curves (Columns 1-5)
    for target_num in range(1, 6):
        target_name = f'Target_{target_num}_PrPb'
        
        # Find source well containing this target
        source_well = None
        for well, info in source_layout.items():
            if info['content'] == target_name:
                source_well = well
                break
        
        if source_well and f'Target_{target_num}_Standards' in dest_mapping:
            dest_wells = dest_mapping[f'Target_{target_num}_Standards']['wells']
            total_transfers += len(dest_wells)
            
            if transfer_5ul_primer_probe(source_well, dest_wells, f'{target_name} (Standards)', transfer_log):
                successful_transfers += len(dest_wells)
    
    protocol.comment("\n" + "="*60)
    protocol.comment("STEP 2: TRANSFERRING HKG CONTROL PRIMER/PROBES")  
    protocol.comment("="*60)
    
    # Transfer HKG controls with improved mapping
    hkg_mappings = [
        ('GAPDH_HKG', 'A1'),  # Use Target_1 as GAPDH proxy
        ('UBC_HKG', 'A2')     # Use Target_2 as UBC proxy
    ]
    
    for hkg_name, source_well in hkg_mappings:
        if source_well in source_layout and hkg_name in dest_mapping:
            dest_wells = dest_mapping[hkg_name]['wells']
            total_transfers += len(dest_wells)
            content_name = f"{source_layout[source_well]['content']} as {hkg_name}"
            
            if transfer_5ul_primer_probe(source_well, dest_wells, content_name, transfer_log):
                successful_transfers += len(dest_wells)
    
    protocol.comment("\n" + "="*60)
    protocol.comment("STEP 3: TRANSFERRING SAMPLE ANALYSIS PRIMER/PROBES")
    protocol.comment("="*60)
    
    # Transfer primer/probes for sample analysis (Columns 8-24)
    for target_num in range(1, 18):
        target_name = f'Target_{target_num}_PrPb'
        
        # Find source well containing this target
        source_well = None
        for well, info in source_layout.items():
            if info['content'] == target_name:
                source_well = well
                break
        
        if source_well and f'Target_{target_num}_Samples' in dest_mapping:
            dest_wells = dest_mapping[f'Target_{target_num}_Samples']['wells']
            total_transfers += len(dest_wells)
            
            if transfer_5ul_primer_probe(source_well, dest_wells, f'{target_name} (Samples)', transfer_log):
                successful_transfers += len(dest_wells)
    
    protocol.comment("\n" + "="*60)
    protocol.comment("STEP 4: TRANSFERRING NTC CONTROLS")
    protocol.comment("="*60)
    
    # Transfer NTC controls to designated wells
    ntc_dest_wells = ['O5', 'P5'] 
    ntc_count = 0
    
    for well, info in source_layout.items():
        if info['content'].startswith('NTC_') and ntc_count < len(ntc_dest_wells):
            dest_well = ntc_dest_wells[ntc_count]
            total_transfers += 1
            
            if transfer_5ul_primer_probe(well, [dest_well], info['content'], transfer_log):
                successful_transfers += 1
            ntc_count += 1
    