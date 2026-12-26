function anpr_gui()
%ANPR_GUI Simple interactive file picker for viewing the recognition stages.
fig=uifigure('Name','Number Plate Recognition','Position',[100 100 470 180]);
g=uigridlayout(fig,[3 1]); g.RowHeight={35,45,'1x'};
uilabel(g,'Text','Classical number plate recognition','FontSize',18,'FontWeight','bold');
uibutton(g,'Text','Choose vehicle image','ButtonPushedFcn',@choose);
status=uilabel(g,'Text','Select a JPG, PNG, BMP or TIFF image.','WordWrap','on');
    function choose(~,~)
        [name,folder]=uigetfile({'*.png;*.jpg;*.jpeg;*.bmp;*.tif;*.tiff','Images'});
        if isequal(name,0), return; end
        status.Text='Processing...'; drawnow;
        try
            [result,stages]=anpr(fullfile(folder,name));
            show_pipeline(result,stages);
            status.Text=sprintf('%s: %s (%.1f ms)',result.status,result.text,result.elapsed_ms);
        catch ex
            status.Text=ex.message;
        end
    end
end
