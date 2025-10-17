library(readxl)
library(dplyr)
library(readxl)
library(ggplot2)

# Function to preprocess complex qPCR data format
preprocess_qpcr_data <- function(file_path, sheet_name = 1) {
  
  print("Reading raw Excel file...")
  
  # Read the entire Excel file
  raw_data <- read_excel(file_path, sheet = sheet_name, col_names = FALSE)
  
  # Find the header row (look for "Well" column or other key indicators)
  header_row <- NULL
  search_patterns <- c("Well", "Sample.Name", "Sample Name", "Target.Name", "Target Name")
  
  for(i in 1:min(100, nrow(raw_data))) {
    row_data <- as.character(raw_data[i, ])
    row_data <- row_data[!is.na(row_data)]  # Remove NAs before checking
    
    # Skip rows with too few non-empty cells (likely not headers)
    if(length(row_data) < 3) {
      next
    }
    
    # Check if this row contains multiple header indicators
    pattern_matches <- 0
    contains_well <- FALSE
    
    for(pattern in search_patterns) {
      if(any(grepl(pattern, row_data, ignore.case = TRUE))) {
        pattern_matches <- pattern_matches + 1
        if(grepl("Well", pattern, ignore.case = TRUE)) {
          contains_well <- TRUE
        }
      }
    }
    
    # A valid header row should:
    # 1. Contain at least one of our key patterns
    # 2. Preferably contain "Well" (most reliable indicator)
    # 3. Have multiple non-empty cells
    if(pattern_matches > 0 && (contains_well || pattern_matches >= 2)) {
      header_row <- i
      print(paste("Found", pattern_matches, "header patterns in row", i))
      if(contains_well) {
        print("Row contains 'Well' column - strong header indicator")
      }
      break
    }
  }
  
  # If we didn't find a clear header, try a more lenient search
  if(is.null(header_row)) {
    print("Primary search failed, trying more lenient approach...")
    
    for(i in 1:min(100, nrow(raw_data))) {
      row_data <- as.character(raw_data[i, ])
      row_data <- row_data[!is.na(row_data)]
      
      # Look for any single pattern but with more cells
      if(length(row_data) >= 5) {  # Must have at least 5 columns
        for(pattern in search_patterns) {
          if(any(grepl(pattern, row_data, ignore.case = TRUE))) {
            header_row <- i
            print(paste("Found header pattern", pattern, "in row", i, "with", length(row_data), "columns"))
            break
          }
        }
        if(!is.null(header_row)) break
      }
    }
  }
  
  # Final fallback: look for any row that looks like column headers
  if(is.null(header_row)) {
    print("Standard patterns not found, looking for typical qPCR column names...")
    
    qpcr_patterns <- c("CT", "Ct", "Cq", "RQ", "SQ", "Sample", "Target", "Well")
    
    for(i in 1:min(50, nrow(raw_data))) {
      row_data <- as.character(raw_data[i, ])
      row_data <- row_data[!is.na(row_data)]
      
      if(length(row_data) >= 3) {
        matches <- sum(sapply(qpcr_patterns, function(pattern) {
          any(grepl(pattern, row_data, ignore.case = TRUE))
        }))
        
        if(matches >= 2) {  # At least 2 qPCR-related terms
          header_row <- i
          print(paste("Found", matches, "qPCR-related terms in row", i))
          break
        }
      }
    }
  }
  
  if(is.null(header_row)) {
    print("Available data preview (first 10 rows):")
    for(i in 1:min(10, nrow(raw_data))) {
      row_preview <- raw_data[i, 1:min(10, ncol(raw_data))]
      print(paste("Row", i, ":", paste(row_preview, collapse = " | ")))
    }
    stop("Could not find header row. Please check the data structure above.")
  }
  
  print(paste("Using header row:", header_row))
  
  # Extract headers and data
  headers <- as.character(raw_data[header_row, ])
  
  # Clean up headers - remove NAs and empty strings, but keep position
  original_length <- length(headers)
  for(i in 1:length(headers)) {
    if(is.na(headers[i]) || headers[i] == "") {
      headers[i] <- paste0("Column_", i)  # Give unnamed columns a name
    }
  }
  
  data_start <- header_row + 1
  
  # Create data frame with proper headers
  qpcr_data <- raw_data[data_start:nrow(raw_data), 1:length(headers)]
  names(qpcr_data) <- headers
  
  # Remove completely empty rows
  qpcr_data <- qpcr_data[rowSums(!is.na(qpcr_data)) > 0, ]
  
  print(paste("Data rows after header:", nrow(qpcr_data)))
  print("Available columns:")
  print(names(qpcr_data))
  
  # Find the relevant columns (flexible column name matching)
  sample_col <- NULL
  target_col <- NULL
  ct_col <- NULL
  
  # Look for sample name column
  sample_patterns <- c("Sample.Name", "Sample Name", "SampleName", "Sample")
  for(pattern in sample_patterns) {
    matches <- grep(pattern, names(qpcr_data), ignore.case = TRUE)
    if(length(matches) > 0) {
      sample_col <- names(qpcr_data)[matches[1]]
      break
    }
  }
  
  # Look for target name column
  target_patterns <- c("Target.Name", "Target Name", "TargetName", "Target")
  for(pattern in target_patterns) {
    matches <- grep(pattern, names(qpcr_data), ignore.case = TRUE)
    if(length(matches) > 0) {
      target_col <- names(qpcr_data)[matches[1]]
      break
    }
  }
  
  # Look for CT column - prioritize exact CT matches
  ct_patterns <- c("^CT$", "^Ct$", "^Cq$", "CT.Mean", "Ct.Mean", "CT Mean", "Ct Mean", "Cq.Mean", "Cq Mean")
  
  print("Searching for CT column...")
  print("All available columns:")
  print(names(qpcr_data))
  
  for(pattern in ct_patterns) {
    matches <- grep(pattern, names(qpcr_data), ignore.case = TRUE)
    if(length(matches) > 0) {
      ct_col <- names(qpcr_data)[matches[1]]
      print(paste("Found CT column:", ct_col, "using pattern:", pattern))
      break
    }
  }
  
  # Print what we found
  print(paste("Sample column:", sample_col))
  print(paste("Target column:", target_col))
  print(paste("CT column:", ct_col))
  
  # Check if we found all required columns
  if(is.null(sample_col) || is.null(target_col) || is.null(ct_col)) {
    print("MISSING COLUMNS DETECTED:")
    print(paste("Sample column found:", !is.null(sample_col)))
    print(paste("Target column found:", !is.null(target_col)))  
    print(paste("CT column found:", !is.null(ct_col)))
    print("\nAll available column names:")
    print(names(qpcr_data))
    print("\nFirst few rows of data to help identify columns:")
    print(head(qpcr_data, 5))
    print("\nSample of data types in each column:")
    for(i in 1:min(5, ncol(qpcr_data))) {
      col_name <- names(qpcr_data)[i]
      sample_vals <- head(qpcr_data[[i]], 3)
      print(paste("Column", col_name, ":", paste(sample_vals, collapse = ", ")))
    }
    stop("Could not find required columns (Sample Name, Target Name, CT). Please check the information above.")
  }
  
  # Extract the three columns we need
  processed_data <- data.frame(
    Sample = as.character(qpcr_data[[sample_col]]),
    Target = as.character(qpcr_data[[target_col]]),
    CT = as.character(qpcr_data[[ct_col]])  # Keep as character first
  )
  
  # Replace "Undetermined" with 40 BEFORE converting to numeric
  print(paste("Found", sum(grepl("undetermined", processed_data$CT, ignore.case = TRUE)), "undetermined values"))
  processed_data$CT <- ifelse(grepl("undetermined", processed_data$CT, ignore.case = TRUE), "40", processed_data$CT)
  
  # Now convert to numeric
  processed_data$CT <- as.numeric(processed_data$CT)
  
  # Remove rows with missing critical data
  processed_data <- processed_data[!is.na(processed_data$Sample) & 
                                     !is.na(processed_data$Target) & 
                                     !is.na(processed_data$CT), ]
  
  # Remove empty strings
  processed_data <- processed_data[processed_data$Sample != "" & 
                                     processed_data$Target != "", ]
  
  print(paste("Final processed data rows:", nrow(processed_data)))
  print("Samples found:")
  print(unique(processed_data$Sample))
  print("Targets found:")
  print(unique(processed_data$Target))
  
  return(processed_data)
}

# NEW FUNCTION: Multi-gene comparison analysis
qpcr_multigene_comparison <- function(file_path, sheet_name = 1, 
                                      target_genes = NULL, 
                                      samples_to_compare = NULL,
                                      use_preprocessing = TRUE) {
  
  if(use_preprocessing) {
    print("=== PREPROCESSING DATA ===")
    df <- preprocess_qpcr_data(file_path, sheet_name)
  } else {
    print("=== LOADING SIMPLE FORMAT ===")
    raw <- read_excel(file_path, sheet = sheet_name)
    df <- data.frame(
      Sample = as.character(raw[[1]]),
      Target = as.character(raw[[2]]),
      CT = as.character(raw[[3]])
    )
    df$CT <- ifelse(grepl("undetermined", df$CT, ignore.case = TRUE), "40", df$CT)
    df$CT <- as.numeric(df$CT)
    df <- df[!is.na(df$Sample) & !is.na(df$Target) & !is.na(df$CT), ]
  }
  
  print("=== STARTING MULTI-GENE COMPARISON ===")
  print(paste("Loaded", nrow(df), "data points"))
  
  # Find housekeeping gene
  hkg <- unique(df$Target)[grepl("HPRT", unique(df$Target), ignore.case = TRUE)]
  if(length(hkg) == 0) {
    stop("No HPRT housekeeping gene found")
  }
  hkg <- hkg[1]
  print(paste("Using housekeeping gene:", hkg))
  
  # Determine genes to analyze
  all_genes <- unique(df$Target)
  if(is.null(target_genes)) {
    genes_to_analyze <- setdiff(all_genes, hkg)  # Exclude housekeeping
  } else {
    genes_to_analyze <- target_genes[target_genes %in% all_genes]
    missing_genes <- target_genes[!target_genes %in% all_genes]
    if(length(missing_genes) > 0) {
      warning(paste("Genes not found:", paste(missing_genes, collapse = ", ")))
    }
  }
  
  # Determine samples to compare
  all_samples <- unique(df$Sample)
  if(is.null(samples_to_compare)) {
    samples_to_analyze <- all_samples
  } else {
    samples_to_analyze <- samples_to_compare[samples_to_compare %in% all_samples]
    missing_samples <- samples_to_compare[!samples_to_compare %in% all_samples]
    if(length(missing_samples) > 0) {
      warning(paste("Samples not found:", paste(missing_samples, collapse = ", ")))
    }
  }
  
  print(paste("Genes to analyze:", paste(genes_to_analyze, collapse = ", ")))
  print(paste("Samples to compare:", paste(samples_to_analyze, collapse = ", ")))
  
  # Find baseline sample
  baseline <- unique(df$Sample)[grepl("NT", unique(df$Sample), ignore.case = TRUE)]
  if(length(baseline) == 0) {
    baseline <- unique(df$Sample)[1]
  }
  baseline <- baseline[1]
  print(paste("Using baseline sample:", baseline))
  
  # Calculate HPRT1 mean CT for each sample
  hprt_means <- df[df$Target == hkg, ] %>%
    group_by(Sample) %>%
    summarise(HPRT_Mean = mean(CT, na.rm = TRUE), .groups = 'drop')
  
  # Process all target genes
  all_results <- data.frame()
  
  for(gene in genes_to_analyze) {
    print(paste("\n=== Processing gene:", gene, "==="))
    
    gene_data <- df[df$Target == gene, ]
    gene_data <- merge(gene_data, hprt_means, by = "Sample")
    gene_data$Delta_CT <- gene_data$CT - gene_data$HPRT_Mean
    
    gene_summary <- gene_data %>%
      group_by(Sample) %>%
      summarise(
        Mean_CT = mean(CT, na.rm = TRUE),
        Delta_CT_Mean = mean(Delta_CT, na.rm = TRUE),
        Delta_CT_SD = sd(Delta_CT, na.rm = TRUE),
        n = n(),
        .groups = 'drop'
      )
    
    # Get baseline Delta CT
    baseline_delta_ct <- gene_summary$Delta_CT_Mean[gene_summary$Sample == baseline]
    if(length(baseline_delta_ct) == 0) {
      baseline_delta_ct <- gene_summary$Delta_CT_Mean[1]
    }
    
    # Calculate ΔΔCT and Fold Change
    gene_summary$Delta_Delta_CT <- gene_summary$Delta_CT_Mean - baseline_delta_ct
    gene_summary$Fold_Change <- 2^(-gene_summary$Delta_Delta_CT)
    gene_summary$FC_SD <- gene_summary$Fold_Change * log(2) * gene_summary$Delta_CT_SD
    gene_summary$Gene <- gene
    
    all_results <- rbind(all_results, gene_summary)
  }
  
  # Filter to only requested samples
  all_results <- all_results[all_results$Sample %in% samples_to_analyze, ]
  
  # Cap values for visualization
  all_results$Fold_Change_Capped <- pmin(all_results$Fold_Change, 1000)
  all_results$FC_SD_Capped <- pmin(all_results$FC_SD, 1000)
  
  # Create comparison plot with genes grouped by sample
  print("\n=== Creating multi-gene comparison plot ===")
  
  p <- ggplot(all_results, aes(x = Sample, y = Fold_Change_Capped, fill = Gene)) +
    geom_bar(stat = "identity", position = position_dodge(width = 0.8), 
             color = "black", size = 0.3, alpha = 0.8) +
    geom_errorbar(aes(ymin = pmax(0, Fold_Change_Capped - FC_SD_Capped), 
                      ymax = Fold_Change_Capped + FC_SD_Capped),
                  position = position_dodge(width = 0.8),
                  width = 0.25, size = 0.5) +
    geom_hline(yintercept = 1, linetype = "dashed", color = "red", size = 1) +
    theme_minimal() +
    theme(
      axis.text.x = element_text(angle = 45, hjust = 1, size = 11),
      panel.grid.minor = element_blank(),
      plot.title = element_text(size = 14, face = "bold"),
      plot.subtitle = element_text(size = 11, color = "gray40"),
      axis.title = element_text(size = 12),
      legend.position = "right"
    ) +
    labs(
      title = "Multi-Gene Expression Comparison",
      subtitle = paste("ΔΔCT method normalized to", hkg, "| Baseline:", baseline),
      x = "Sample",
      y = "Fold Change (capped at 1000)",
      fill = "Gene"
    ) +
    scale_y_continuous(expand = c(0, 0), limits = c(0, NA)) +
    scale_fill_brewer(palette = "Set2")
  
  print(p)
  
  print("\n=== RESULTS SUMMARY ===")
  summary_table <- all_results[, c("Sample", "Gene", "Delta_CT_Mean", "Delta_Delta_CT", "Fold_Change", "FC_SD")]
  print(summary_table)
  
  return(list(
    results = all_results,
    plot = p
  ))
}


# Insert your file path
file_path <- "~/Downloads/GM 18 HEK293 Co-transfection.xlsx"

# Example 2: Compare specific genes across all samples
output_selected_genes <- qpcr_multigene_comparison(
  file_path, 
  sheet_name = "Results",
  target_genes = c("IFNL2", "HPRT1", "IFNL3", "IFNA2", "IFNB1", "IFNL1"),
  use_preprocessing = TRUE
)